import crypto from "crypto";
import { batches, telemetryRing } from "./storage.js";
import {
  BATCH_SECONDS,
  CHAIN_MODE,
  CHAIN_RPC,
  NOTARY_ADDRESS,
} from "./config.js";
import { ethers, Wallet } from "ethers";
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

  provider = new ethers.JsonRpcProvider(CHAIN_RPC);

  const privateKey = process.env.PRIVATE_KEY;
  if (!privateKey) {
    console.warn("PRIVATE_KEY not set; chain writes disabled.");
    return;
  }

  signer = new Wallet(privateKey, provider);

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
    const bucketEnd = now;

    const rows = currentBucket.length;
    if (rows === 0) return;

    const hash = sha256Hex(currentBucket);
    const key = `${bucketStart}-${bucketEnd}`;

    let txId: string | undefined;

    // -----------------------------------
    // WRITE TO BLOCKCHAIN (Sepolia-ready)
    // -----------------------------------

    if (notary && provider) {
      try {
        const startSubmit = Date.now();

        const txResponse = await notary.recordBatch(
          "SMR-001",
          bucketStart,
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
      start: bucketStart,
      end: bucketEnd,
      rows,
      hash,
      txId,
    });

    if (batches.length > 1000) batches.shift();

    currentBucket = [];
    bucketStart = now;

  }, BATCH_SECONDS * 1000);
}

// -----------------------------------

export function pushToBatch(doc: unknown) {
  currentBucket.push(doc);
  if (currentBucket.length > 1200) currentBucket.shift();
}

// -----------------------------------

export function recomputeHash(start: number, end: number) {
  const slice = telemetryRing.filter(
    (t) => t.ts >= start && t.ts <= end
  );
  return sha256Hex(slice);
}