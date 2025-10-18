import crypto from "crypto";
import { batches, telemetryRing } from "./storage.js";
import {
  BATCH_SECONDS,
  CHAIN_MODE,
  CHAIN_RPC,
  NOTARY_ADDRESS,
} from "./config.js";
import { ethers, Wallet } from "ethers";

let currentBucket: any[] = [];
let bucketStart = 0;

function sha256Hex(obj: unknown) {
  return crypto.createHash("sha256").update(JSON.stringify(obj)).digest("hex");
}

// Optional hardhat client
let provider: ethers.JsonRpcProvider | null = null;
let signer: ethers.Signer | null = null;
let notary: ethers.Contract | null = null;

async function initChain() {
  if (CHAIN_MODE !== "hardhat") return;
  provider = new ethers.JsonRpcProvider(CHAIN_RPC);
  const privateKey = process.env.PRIVATE_KEY;
  if (!privateKey) {
    console.warn("PRIVATE_KEY not set; chain writes will be skipped.");
    return;
  }
  signer = new Wallet(privateKey, provider);
  if (!NOTARY_ADDRESS) {
    console.warn("NOTARY_ADDRESS not set; chain writes will be skipped.");
    return;
  }
  const abi = [
    "function recordBatch(string reactorId,uint64 startTime,uint64 endTime,bytes32 dataHash,uint32 rows) public returns (bytes32)",
    "event BatchRecorded(bytes32 key,string reactorId,bytes32 dataHash)",
  ];
  notary = new ethers.Contract(NOTARY_ADDRESS, abi, signer);
}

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
    if (CHAIN_MODE === "hardhat" && notary) {
      try {
        const r = await notary.recordBatch(
          "SMR-001",
          bucketStart,
          bucketEnd,
          `0x${hash}`,
          rows
        );
        const tx = await r.wait();
        txId = tx?.hash;
      } catch (e) {
        console.warn("Chain write failed:", e);
      }
    }

    batches.push({ key, start: bucketStart, end: bucketEnd, rows, hash, txId });
    if (batches.length > 1000) batches.shift();

    // reset
    currentBucket = [];
    bucketStart = now;
  }, BATCH_SECONDS * 1000);
}

export function pushToBatch(doc: unknown) {
  currentBucket.push(doc);
  if (currentBucket.length > 1200) currentBucket.shift();
}

// expose a function to reconstruct/verify a batch off telemetryRing
export function recomputeHash(start: number, end: number) {
  const slice = telemetryRing.filter((t) => t.ts >= start && t.ts <= end);
  return sha256Hex(slice);
}
