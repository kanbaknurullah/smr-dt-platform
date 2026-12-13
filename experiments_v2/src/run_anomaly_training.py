"""
Experiment E2b - sensitivity of the OC-SVM false-alarm rate on manoeuvres to the training and
calibration data.

In E2 the physics-feature OC-SVM was trained on 40 nominal + 40 load-following runs and its threshold
calibrated on 60 + 60 validation runs; 7 % of load-following TEST runs then alarmed, against a 5 %
budget. This experiment keeps (nu, gamma) fixed at the E2 selection and varies only the data:
  base      : E2 as reported (train 40 + 40, calibration 60 + 60, 6,000 training samples)
  cal100    : calibration on 100 + 100 runs
  augmented : training on 120 nominal + 120 standard + 120 widened load-following runs
              (depth 10-30 %, ramps and holds 5-25 min; 20,000 samples); calibration on
              100 + 100 + 100 runs of the same three kinds
Test sets: the E2 test runs (seeds 2000+i) plus 200 widened load-following runs (seed 2600), which
the base detector has never seen.

Output: results/E2b_training_sensitivity.csv
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

import run_anomaly as A
from run_prognostics import wilson
from smr_model import SCENARIOS, simulate

OUT = Path(__file__).resolve().parents[1] / "results"
WIDE = dict(lf_depth=(0.10, 0.30), lf_ramp=(300, 1500), lf_hold=(300, 1500))
KEYS = ["T", "m", "P", "dTdt", "r"]


def main():
    t0 = time.time()
    sel = json.loads((OUT / "E2_meta.json").read_text())["selected"]["OC-SVM (physics features, Eq. 3)"]
    test = {s: simulate(s, 200, seed=2000 + i) for i, s in enumerate(SCENARIOS)}
    test["S5w_load_follow_wide"] = simulate("S5_load_follow", 200, seed=2600, **WIDE)
    Ft = {s: A.features(b) for s, b in test.items()}

    tr_base = [simulate("S6_nominal", 40, seed=900), simulate("S5_load_follow", 40, seed=901)]
    tr_aug = [simulate("S6_nominal", 120, seed=950), simulate("S5_load_follow", 120, seed=951),
              simulate("S5_load_follow", 120, seed=952, **WIDE)]
    cal60 = [simulate("S5_load_follow", 60, seed=1004), simulate("S6_nominal", 60, seed=1005)]   # = E2 validation
    cal100 = [simulate("S5_load_follow", 100, seed=1104), simulate("S6_nominal", 100, seed=1105)]
    cal_aug = cal100 + [simulate("S5_load_follow", 100, seed=1106, **WIDE)]
    variants = {"base": (tr_base, cal60, 6000), "cal100": (tr_base, cal100, 6000), "augmented": (tr_aug, cal_aug, 20000)}

    rows = []
    for vname, (tr, cal, nmax) in variants.items():
        det = A.OCSVMDetector(KEYS, sel["nu"], sel["gamma"]).fit([A.features(b)[0] for b in tr], n_max=nmax)
        det.thr = A.calibrate([det.score(A.features(b)[0]) for b in cal])
        for s, (F, tt) in Ft.items():
            b = test[s]
            ta = A.first_time(det.flags(F) | A.rule_flags(F), tt)        # hybrid, as in Algorithm 1
            normal = s in A.NORMAL or s.startswith("S5w")
            if normal:
                k = int(np.isfinite(ta).sum())
                med = np.nan
            else:
                ok = np.isfinite(ta) & (ta >= b.t_fault)
                k = int(ok.sum())
                med = np.nanmedian(np.where(ok, ta - b.t_fault, np.nan)) / 60 if k else np.nan
            lo, hi = wilson(k, len(ta))
            rows.append(dict(variant=vname, scenario=s, kind="false alarm" if normal else "detection",
                             rate=k / len(ta), ci_lo=lo, ci_hi=hi, delay_median_min=med,
                             n_support_vectors=int(det.svm.support_vectors_.shape[0]), threshold=det.thr))
        print(f"{vname} done ({time.time()-t0:.0f}s)")
    res = pd.DataFrame(rows)
    res.to_csv(OUT / "E2b_training_sensitivity.csv", index=False)
    print(res.pivot_table(index="scenario", columns="variant", values="rate").round(3).to_string())
    print(res.pivot_table(index="scenario", columns="variant", values="delay_median_min").round(2).to_string())


if __name__ == "__main__":
    main()
