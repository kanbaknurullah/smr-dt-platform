import { Telemetry } from "./types.js";

export const telemetryRing: Telemetry[] = [];
export const batches: {
  key: string;
  start: number;
  end: number;
  rows: number;
  hash: string;
  txId?: string;
  firstTs?: number;
  lastTs?: number;
}[] = [];

export function pushTelemetry(t: Telemetry) {
  telemetryRing.push(t);
  if (telemetryRing.length > 3600) telemetryRing.shift(); // keep last ~1h
}
