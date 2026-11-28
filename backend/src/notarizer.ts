import crypto from "crypto";
import { batches, telemetryRing } from "./storage.js";
import {
  BATCH_SECONDS,
  CHAIN_MODE,
  CHAIN_RPC,
  NOTARY_ADDRESS,
} from "./config.js";
import { ethers } from "ethers";
import { signer as sharedSigner } from "./chain.js";
import { saveMetric } from "./blockchain_metrics.ts";
import { addMetric } from "./metricsStore.ts";

let currentBucket: any[] = [];
let bucketStart = 0;

function sha256Hex(obj: unknown) {
  return crypto.createHash("sha256")
    .update(JSON.stringify(obj))
    .digest("hex");
}

// -----------------------------------
// Blockchain client
// -----------------------------------

let provider: ethers.JsonRpcProvider | null = null;
let signer: ethers.Signer | null = null;
let notary: ethers.Contract | null = null;

async function initChain() {
  if (!CHAIN_RPC) {
    console.warn("CHAIN_RPC not set; chain disabled.");
    return;
  }

  provider = new ethers.JsonRpcProvider(CHAIN_RPC, undefined, { cacheTimeout: -1 });

  const privateKey = process.env.PRIVATE_KEY;
  if (!privateKey) {
    console.warn("PRIVATE_KEY not set; chain writes disabled.");
    return;
  }

  // Reuse the shared nonce-managed signer from chain.ts; a second Wallet for the
  // same key would race the anomaly-check transactions for nonces.
  signer = sharedSigner;

  if (!NOTARY_ADDRESS) {
    console.warn("NOTARY_ADDRESS not set; chain writes disabled.");
    return;
  }

  const abi = [
    "function recordBatch(string reactorId,uint64 startTime,uint64 endTime,bytes32 dataHash,uint32 rows) public returns (bytes32)",
    "event BatchRecorded(bytes32 key,string reactorId,bytes32 dataHash)",
  ];

  notary = new ethers.Contract(NOTARY_ADDRESS, abi, signer);

  console.log(`🔗 Chain initialized (${CHAIN_MODE})`);
}

// -----------------------------------
// Main batcher
// -----------------------------------

export async function startBatcher() {
  await initChain();

  setInterval(async () => {
    const now = Math.floor(Date.now() / 1000);
    if (bucketStart === 0) bucketStart = now;
    if (currentBucket.length === 0) return;

    // Close the batch synchronously, before any await: records that arrive while
    // the transaction is confirming belong to the next batch and must not be lost.
    const batchRows = currentBucket;
    currentBucket = [];
    const batchStart = bucketStart;
    const bucketEnd = now;
    bucketStart = now;

    const rows = batchRows.length;
    const hash = sha256Hex(batchRows);
    const key = `${batchStart}-${bucketEnd}`;
    // exact timestamps of the first and last record, used to re-select the same
    // records from the archive during verification
    const firstTs = (batchRows[0] as any).ts as number;
    const lastTs = (batchRows[rows - 1] as any).ts as number;

    let txId: string | undefined;

    // -----------------------------------
    // WRITE TO BLOCKCHAIN (Sepolia-ready)
    // -----------------------------------

    if (notary && provider) {
      try {
        const startSubmit = Date.now();

        const txResponse = await notary.recordBatch(
          "SMR-001",
          batchStart,
          bucketEnd,
          `0x${hash}`,
          rows
        );

        const submitLatency = Date.now() - startSubmit;

        const startConfirm = Date.now();
        const receipt = await txResponse.wait();
        const confirmLatency = Date.now() - startConfirm;
        const totalLatency = Date.now() - startSubmit;

        // 🔥 Get block info safely
        const block = await provider.getBlock(receipt.blockNumber);

        // 🔥 NEW — compute real transaction cost
        const gasUsed = receipt.gasUsed;
        const gasPrice = receipt.effectiveGasPrice ?? 0n;
        const txCostWei = gasUsed * gasPrice;
        const txCostEth = Number(txCostWei) / 1e18;

        txId = receipt.hash;

        const metric = {
          timestamp: new Date().toISOString(),
          network: CHAIN_MODE,
          txHash: receipt.hash,
          gasUsed: gasUsed.toString(),
          gasPriceWei: gasPrice.toString(),
          txCostEth,
          blockNumber: receipt.blockNumber,
          blockTimestamp: block?.timestamp ?? null,
          submitLatencyMs: submitLatency,
          confirmLatencyMs: confirmLatency,
          totalLatencyMs: totalLatency,
          rows,
          status: "success",
        };

        console.log("BLOCKCHAIN_METRIC", metric);

        await saveMetric(metric);
        addMetric(metric);

      } catch (e) {
        console.warn("Chain write failed:", e);

        await saveMetric({
          timestamp: new Date().toISOString(),
          network: CHAIN_MODE,
          status: "failed",
          error: String(e),
          rows,
        });
      }
    }

    // -----------------------------------
    // local batch record
    // -----------------------------------

    batches.push({
      key,
      start: batchStart,
      end: bucketEnd,
      rows,
      hash,
      txId,
      firstTs,
      lastTs,
    });

    if (batches.length > 1000) batches.shift();

  }, BATCH_SECONDS * 1000);
}

// -----------------------------------

export function pushToBatch(doc: unknown) {
  currentBucket.push(doc);
  if (currentBucket.length > 1200) currentBucket.shift();
}

// -----------------------------------

// Recompute a batch digest from the telemetry archive. firstTs/lastTs are the exact
// timestamps of the batch's first and last record (see the batch record).
export function recomputeHash(firstTs: number, lastTs: number) {
  const slice = telemetryRing.filter(
    (t) => t.ts >= firstTs && t.ts <= lastTs
  );
  return sha256Hex(slice);
}