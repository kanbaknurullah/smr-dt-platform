import fs from "fs";

const metrics: any[] = [];

export function recordMetric(m: any) {
  metrics.push(m);
}

export function flushMetrics() {
  fs.writeFileSync(
    "blockchain_metrics1.csv",
    "txHash,gasUsed,blockNumber,latencyMs,blockTimestamp\n" +
    metrics.map(m =>
      `${m.txHash},${m.gasUsed},${m.blockNumber},${m.latencyMs},${m.blockTimestamp}`
    ).join("\n")
  );
}