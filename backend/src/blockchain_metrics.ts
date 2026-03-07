import fs from "fs";

const FILE = "blockchain_metrics1.csv";

export async function saveMetric(metric: any) {
  const exists = fs.existsSync(FILE);

  // ----------------------------------
  // Header (Q1-ready schema)
  // ----------------------------------
  if (!exists) {
    fs.writeFileSync(
      FILE,
      "timestamp,network,status,txHash,gasUsed,gasPriceWei,txCostEth,blockNumber,blockTimestamp,submitLatencyMs,confirmLatencyMs,totalLatencyMs,rows,error\n"
    );
  }

  const line =
    `${metric.timestamp ?? ""},` +
    `${metric.network ?? ""},` +
    `${metric.status ?? ""},` +
    `${metric.txHash ?? ""},` +
    `${metric.gasUsed ?? ""},` +
    `${metric.gasPriceWei ?? ""},` +
    `${metric.txCostEth ?? ""},` +
    `${metric.blockNumber ?? ""},` +
    `${metric.blockTimestamp ?? ""},` +
    `${metric.submitLatencyMs ?? ""},` +
    `${metric.confirmLatencyMs ?? ""},` +
    `${metric.totalLatencyMs ?? ""},` +
    `${metric.rows ?? ""},` +
    `${metric.error ?? ""}\n`;

  fs.appendFileSync(FILE, line);
}