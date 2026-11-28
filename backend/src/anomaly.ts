import { Telemetry } from "./types.js";

/**
 * Lightweight streaming anomaly monitor (no ML dependencies).
 *
 * For each channel, the mean of the last SHORT samples is compared with a
 * baseline built from older samples (LAG..BASELINE samples ago). Because the
 * baseline excludes the most recent LAG samples, a slow drift does not pull the
 * baseline along with it, which is what made the earlier rolling z-score blind
 * to slow loss-of-flow transients and noisy under nominal operation.
 * The score is the largest |z| over channels. An alert is raised once, on the
 * sample at which the score has stayed above THRESHOLD for PERSIST consecutive
 * samples; the next alert needs the score to fall below and rise again.
 *
 * The same code runs in the backend (index.ts) and in the offline replay
 * (experiments_v2/src/monitor_replay.ts).
 */
export const CHANNELS = ["core_outlet_temp_C", "primary_pressure_MPa", "primary_flow_kg_s", "power_MWth"] as const;
export const SHORT = 10;      // s, recent window
export const LAG = 60;        // s, excluded from the baseline
export const BASELINE = 600;  // s, total history kept per channel
export const THRESHOLD = 4;
export const PERSIST = 5;

function meanStd(a: number[]) {
  const m = a.reduce((x, y) => x + y, 0) / a.length;
  const v = a.reduce((x, y) => x + (y - m) ** 2, 0) / Math.max(1, a.length - 1);
  return [m, Math.sqrt(v)];
}

export function createMonitor() {
  const hist: Record<string, number[]> = Object.fromEntries(CHANNELS.map((c) => [c, []]));
  let above = 0; // consecutive samples above THRESHOLD

  return {
    /** Feed one 1 Hz sample; returns the score and whether an alert is raised now. */
    update(t: Telemetry): { score: number; alert: boolean } {
      let score = 0;
      for (const c of CHANNELS) {
        const arr = hist[c];
        arr.push(t.signals[c]);
        if (arr.length > BASELINE) arr.shift();
        if (arr.length < LAG + 60) continue; // need at least one minute of baseline
        const base = arr.slice(0, arr.length - LAG);
        const recent = arr.slice(-SHORT);
        const [mb, sb] = meanStd(base);
        const [mr] = meanStd(recent);
        score = Math.max(score, Math.abs(mr - mb) / Math.max(sb, 1e-6));
      }
      above = score > THRESHOLD ? above + 1 : 0;
      return { score, alert: above === PERSIST };
    },
  };
}

/** Envelope used for on-chain breach records (same integers as the deployed AnomalyGuardian). */
export const ENVELOPE = { tempC: 320, pressureMPa: 16, flux: 1 };
