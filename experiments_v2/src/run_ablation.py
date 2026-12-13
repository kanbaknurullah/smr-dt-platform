"""
Experiment E6 - ablation of the two analytic components: probabilistic early warning (BSTS-DT, E1)
and hybrid anomaly detection (OC-SVM on physics features with the rule envelope, E2).

Both components run on the same 1,400 test transients (identical seeds in E1 and E2), so their
first-alarm times (E1_alarms.npz, E2_alarms.npz) can be combined run by run. For each scenario the
script reports, for each component alone, for their union (either raises a risk event) and for their
conjunction (both do):
  * the share of runs with an alarm after fault onset (any alarm in S5/S6 is a false alarm);
  * for trip scenarios S1-S3, the share of runs warned before the trip and the median lead time;
  * the trip-warning false-alarm rate, i.e. the share of runs WITHOUT a physical trip (S4-S7) in
    which the component raised an alarm. This is the quantity the E1 budget constrains to 5 %.

Output: results/E6_ablation.csv
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from run_prognostics import N_TEST
from smr_model import SCENARIOS, simulate

OUT = Path(__file__).resolve().parents[1] / "results"
BSTS = "BSTS-LLT + DT energy balance (proposed)"
HYB = "Hybrid: rule OR OC-SVM physics (Alg. 1)"


def main():
    a1 = np.load(OUT / "E1_alarms.npz")
    a2 = np.load(OUT / "E2_alarms.npz")
    rows = []
    for i, s in enumerate(SCENARIOS):
        b = simulate(s, N_TEST, seed=2000 + i)                  # identical to the E1/E2 test sets
        tb, tf = b.t_breach, b.t_fault
        f = a1[f"{BSTS}|{s}"]
        h = a2[f"{HYB}|{s}"]
        comps = {
            "BSTS-DT early warning only": f,
            "Hybrid anomaly detector only": h,
            "Union (either component)": np.fmin(f, h),
            "Conjunction (both components)": np.where(np.isfinite(f) & np.isfinite(h), np.fmax(f, h), np.nan),
        }
        for name, ta in comps.items():
            alarmed = np.isfinite(ta)
            pre = alarmed & np.isfinite(tf) & (ta < tf)
            r = dict(component=name, scenario=s, n=len(ta), any_alarm_rate=alarmed.mean(),
                     pre_onset_alarm_rate=pre.mean())
            if np.isfinite(tb).any():
                warned = alarmed & ~pre & (ta < tb)
                lead = np.where(warned, tb - ta, np.nan) / 60
                r.update(warned_before_trip_rate=warned.mean(),
                         lead_median_min=np.nanmedian(lead) if warned.any() else np.nan)
            else:
                r.update(trip_warning_false_alarm_rate=alarmed.mean())
            if np.isfinite(tf).any():
                ok = alarmed & ~pre
                r.update(onset_to_alarm_median_min=np.nanmedian(np.where(ok, ta - tf, np.nan)) / 60 if ok.any() else np.nan)
            rows.append(r)
    res = pd.DataFrame(rows)
    res.to_csv(OUT / "E6_ablation.csv", index=False)
    with pd.option_context("display.width", 250):
        print(res.round(3).to_string())


if __name__ == "__main__":
    main()
