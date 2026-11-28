// Offline replay of the streaming backend's anomaly monitor (backend/src/anomaly.ts).
// Driven by run_monitor_replay.py; runs the backend's own monitor code, not a re-implementation.
//
// stdin, one JSON value per line:
//   {"run": "<id>"}                 starts a new run (fresh monitor)
//   [T, p, m, flux, P]              one 1 Hz sample of the five telemetry signals
// stdout, one JSON object per run:
//   {"run": "<id>", "n": samples, "alerts": [sample indices], "max_score": number}
import * as readline from "node:readline";
import { createMonitor, THRESHOLD, PERSIST, SHORT, LAG, BASELINE } from "../../backend/src/anomaly.js";

const rl = readline.createInterface({ input: process.stdin, crlfDelay: Infinity });
let run: string | null = null;
let monitor = createMonitor();
let n = 0, alerts: number[] = [], maxScore = 0;

function flush() {
  if (run !== null) console.log(JSON.stringify({ run, n, alerts, max_score: maxScore }));
}

console.error(JSON.stringify({ THRESHOLD, PERSIST, SHORT, LAG, BASELINE }));
for await (const line of rl) {
  if (!line) continue;
  const v = JSON.parse(line);
  if (!Array.isArray(v)) {
    flush();
    run = String(v.run);
    monitor = createMonitor();
    n = 0; alerts = []; maxScore = 0;
    continue;
  }
  const [T, p, m, flux, P] = v;
  const { score, alert } = monitor.update({
    ts: n, reactor_id: "SMR-001", mode: "scenario",
    signals: { core_outlet_temp_C: T, primary_pressure_MPa: p, primary_flow_kg_s: m, neutron_flux_proxy: flux, power_MWth: P },
  });
  if (alert) alerts.push(n);
  maxScore = Math.max(maxScore, score);
  n++;
}
flush();
