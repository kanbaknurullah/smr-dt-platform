import { Telemetry } from "./types.js";

/**
 * Lightweight streaming anomaly monitor (no ML dependencies).
 *
 * For each channel, the mean of the last SHORT samples is compared with a
 * baseline built from older samples (LAG..BASELINE samples ago). Because the
 * baseline excludes the most recent LAG samples, a slow drift does not pull the
 * baseline along with it, which is what made the earlier rolling z-score blind
 * to slow loss-of-flow transients and noisy under nominal operation.
 * The score is the largest |z| over channels; an alert needs PERSIST
 * consecutive samples above THRESHOLD (see index.ts).
 */
const CHANNELS = ["core_outlet_temp_C", "primary_pressure_MPa", "primary_flow_kg_s", "power_MWth"] as const;
const SHORT = 10;      // s, recent window
const LAG = 60;        // s, excluded from the baseline
const BASELINE = 600;  // s, total history kept per channel
export const THRESHOLD = 4;
export const PERSIST = 5;

const hist: Record<string, number[]> = Object.fromEntries(CHANNELS.map((c) => [c, []]));

function meanStd(a: number[]) {
  const m = a.reduce((x, y) => x + y, 0) / a.length;
  const v = a.reduce((x, y) => x + (y - m) ** 2, 0) / Math.max(1, a.length - 1);
  return [m, Math.sqrt(v)];
}

export function anomalyScore(t: Telemetry): number {
  let worst = 0;
  for (const c of CHANNELS) {
    const arr = hist[c];
    arr.push(t.signals[c]);
    if (arr.length > BASELINE) arr.shift();
    if (arr.length < LAG + 60) continue; // need at least one minute of baseline
    const base = arr.slice(0, arr.length - LAG);
    const recent = arr.slice(-SHORT);
    const [mb, sb] = meanStd(base);
    const [mr] = meanStd(recent);
    const z = Math.abs(mr - mb) / Math.max(sb, 1e-6);
    worst = Math.max(worst, z);
  }
  return worst;
}

/** Envelope used for on-chain breach records (same integers as the deployed AnomalyGuardian). */
export const ENVELOPE = { tempC: 320, pressureMPa: 16, flux: 1 };
