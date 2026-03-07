export interface BlockchainMetric {
  timestamp: string;
  network?: string;
  status?: string;

  txHash?: string;
  gasUsed?: string;
  gasPriceWei?: string;
  txCostEth?: number;

  blockNumber?: number;
  blockTimestamp?: number;

  submitLatencyMs?: number;
  confirmLatencyMs?: number;
  totalLatencyMs?: number;

  rows?: number;
  error?: string;
}

export const blockchainMetrics: BlockchainMetric[] = [];

export function addMetric(m: BlockchainMetric) {
  blockchainMetrics.push(m);

  // keep last 10,000 metrics
  if (blockchainMetrics.length > 10000) {
    blockchainMetrics.shift();
  }
}