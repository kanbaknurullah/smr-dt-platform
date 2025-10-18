import { signer } from "./chain.js";
import { TransactionRequest, TransactionResponse } from "ethers";

let pendingNoncePromise: Promise<number> | null = null;
let nextNonce: number | null = null;

export async function sendWithQueue(
  txRequest: TransactionRequest
): Promise<TransactionResponse> {
  // Ensure sequential access
  if (!pendingNoncePromise) {
    pendingNoncePromise = signer.getNonce("pending").then((n) => {
      nextNonce = n;
      return n;
    });
  }

  // Wait until we have the nonce
  await pendingNoncePromise;

  // Assign nonce
  const nonce = nextNonce!;
  nextNonce! += 1;

  // Actually send
  const tx = await signer.sendTransaction({ ...txRequest, nonce });

  // When mined, release lock
  tx.wait().finally(() => {
    // optional: reset pendingNoncePromise when idle
  });

  return tx;
}

// promise that resolves when the previous send is done
let lastSend: Promise<any> = Promise.resolve();

export async function sendWithQueueCompliance(
  txRequest: TransactionRequest
): Promise<TransactionResponse> {
  // ensure sequential
  await lastSend;

  // get next nonce from mempool not from chain
  const currentNonce = await signer.getNonce("pending");

  const tx = await signer.sendTransaction({ ...txRequest, nonce: currentNonce });

  lastSend = tx.wait().catch(() => {});
  return tx;
}