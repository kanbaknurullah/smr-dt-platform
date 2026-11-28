"""E4: offline replay of the streaming prototype's anomaly monitor.

The telemetry comes from the live simulator's plant model (simulation/plant.py) and
the alerts from the backend's own monitor code (backend/src/anomaly.ts, run through
monitor_replay.mts with tsx), so the numbers describe the deployed prototype exactly.

Three settings, 100 seeded runs each:
  demo     short demo cycle: 120 s nominal, 10 min ramp to 65 % flow, 20 min in total
  default  default simulator cycle: 20 min nominal, 60 min ramp to 65 % flow, 2 h in total
  nominal  1 h of nominal operation (false alerts)

Outputs: results/E4_monitor_replay.csv (one row per run), results/E4_meta.json (summary).
Requires Node 20+ and `npm ci` in backend/ (for tsx).
"""
import json
import random
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "simulation"))
from plant import Plant  # noqa: E402

RES = REPO / "experiments_v2" / "results"
TSX = REPO / "backend" / "node_modules" / ".bin" / "tsx"
RUNNER = Path(__file__).with_name("monitor_replay.mts")
T_TRIP = 320.0
N_RUNS = 100

SETTINGS = {
    #          onset_s ramp_s flow_end duration_s seed0
    "demo":    (120,    600,   0.65,    1200,      4000),
    "default": (1200,   3600,  0.65,    7200,      4100),
    "nominal": (None,   0,     1.0,     3600,      4200),
}


def generate():
    """Yield (run_id, setting, seed, samples, true_temp, flow_fraction) for every run."""
    for name, (onset, ramp, f_end, dur, seed0) in SETTINGS.items():
        for i in range(N_RUNS):
            seed = seed0 + i
            plant = Plant(onset if onset is not None else 10**9, ramp, f_end, random.Random(seed))
            samples, temp, frac = [], np.empty(dur), np.empty(dur)
            for t in range(dur):
                s = plant.step(t)
                samples.append([s["core_outlet_temp_C"], s["primary_pressure_MPa"], s["primary_flow_kg_s"],
                                s["neutron_flux_proxy"], s["power_MWth"]])
                temp[t], frac[t] = plant.temp, plant.flow_fraction(t)
            yield f"{name}-{seed}", name, seed, samples, temp, frac


def main():
    t_start = time.time()
    runs, lines = {}, []
    for run_id, name, seed, samples, temp, frac in generate():
        runs[run_id] = (name, seed, temp, frac)
        lines.append(json.dumps({"run": run_id}))
        lines.extend(json.dumps(s, separators=(",", ":")) for s in samples)
    proc = subprocess.run([str(TSX), str(RUNNER)], input="\n".join(lines) + "\n",
                          capture_output=True, text=True, check=True)
    params = json.loads(proc.stderr.strip().splitlines()[0])
    out = {r["run"]: r for r in map(json.loads, proc.stdout.strip().splitlines())}
    assert set(out) == set(runs), "monitor replay lost runs"

    rows = []
    for run_id, (name, seed, temp, frac) in runs.items():
        onset, ramp, f_end, dur, _ = SETTINGS[name]
        r = out[run_id]
        assert r["n"] == dur
        alerts = r["alerts"]
        breach = np.flatnonzero(temp >= T_TRIP)
        t_trip = int(breach[0]) if breach.size else None
        row = dict(run=run_id, setting=name, seed=seed, n_alerts=len(alerts), max_score=round(r["max_score"], 2))
        if onset is not None:
            post = [a for a in alerts if a >= onset]
            a0 = post[0] if post else None
            row.update(
                pre_onset_alerts=sum(a < onset for a in alerts),
                detected=a0 is not None,
                delay_s=(a0 - onset) if a0 is not None else None,
                flow_fraction_at_alert=round(float(frac[a0]), 4) if a0 is not None else None,
                temp_true_at_alert_C=round(float(temp[a0]), 2) if a0 is not None else None,
                trip_after_onset_s=(t_trip - onset) if t_trip is not None else None,
                lead_before_trip_s=(t_trip - a0) if (a0 is not None and t_trip is not None) else None,
            )
        rows.append(row)

    import pandas as pd
    df = pd.DataFrame(rows)
    df.to_csv(RES / "E4_monitor_replay.csv", index=False)

    def q(x):
        x = np.asarray([v for v in x if v is not None and not pd.isna(v)], dtype=float)
        if x.size == 0:
            return None
        return dict(n=int(x.size), median=float(np.median(x)), p25=float(np.percentile(x, 25)),
                    p75=float(np.percentile(x, 75)), min=float(x.min()), max=float(x.max()))

    summary = {"monitor": params, "n_runs_per_setting": N_RUNS, "settings": {}}
    for name, (onset, ramp, f_end, dur, seed0) in SETTINGS.items():
        d = df[df.setting == name]
        s = dict(onset_s=onset, ramp_s=ramp, flow_end=f_end, duration_s=dur, seeds=[seed0, seed0 + N_RUNS - 1])
        if onset is None:
            hours = len(d) * dur / 3600
            s.update(hours=hours, alerts=int(d.n_alerts.sum()), runs_with_alert=int((d.n_alerts > 0).sum()),
                     alerts_per_hour=float(d.n_alerts.sum() / hours), max_score=q(d.max_score))
        else:
            s.update(detection_rate=float(d.detected.mean()), runs_with_pre_onset_alert=int((d.pre_onset_alerts > 0).sum()),
                     delay_s=q(d.delay_s), flow_fraction_at_alert=q(d.flow_fraction_at_alert),
                     temp_true_at_alert_C=q(d.temp_true_at_alert_C), trip_after_onset_s=q(d.trip_after_onset_s),
                     lead_before_trip_s=q(d.lead_before_trip_s), max_score=q(d.max_score))
        summary["settings"][name] = s
    summary["runtime_s"] = round(time.time() - t_start, 1)
    (RES / "E4_meta.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
