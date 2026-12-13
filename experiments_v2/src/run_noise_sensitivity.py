"""
Experiment E5 - sensitivity of early warning (E1) and anomaly detection (E2) to sensor noise.

The three measurement-noise standard deviations (outlet temperature, flow, thermal power) are scaled
by a common factor k in {0.5, 1, 2, 3}; process fluctuations are unchanged. For every k:
  * the noise-dependent model parameters (ARIMA, LLT variances) are re-estimated on a nominal fit run
    generated at that noise level, as an operator would do after commissioning;
  * the hyper-parameters selected at k = 1 in E1/E2 (E1_meta.json, E2_meta.json) are kept fixed;
  * every alarm threshold is re-calibrated on validation runs at that noise level to the same 5 %
    false-alarm budget, and all numbers are computed on disjoint test runs.
Seeds differ from E1/E2 (offset 10000), so k = 1 is an independent replication of the main results.

Output: results/E5_noise_sensitivity.csv, results/E5_meta.json
"""
from __future__ import annotations

import dataclasses
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

import detectors as D
import run_anomaly as A
from run_prognostics import BREACH, NOBREACH, FA_BUDGET, outcome, calibrate, wilson
from smr_model import PLANT, NOISE, SCENARIOS, simulate

OUT = Path(__file__).resolve().parents[1] / "results"
K_GRID = [0.5, 1.0, 2.0, 3.0]
N_VAL, N_TEST = 100, 200
SEED0 = 10_000
E1_METHODS = ["Pre-trip alarm (fixed level)", "EWMA chart", "Linear-trend extrapolation (OLS)", "ARIMA(1,1,1)",
              "BSTS-LLT on temperature (proposed)", "BSTS-LLT + DT energy balance (proposed)"]


def stat_fn(name, cfg, fitted):
    if name == "Pre-trip alarm (fixed level)":
        return lambda b: D.stat_level(b.T_meas)
    if name == "EWMA chart":
        return lambda b: D.stat_ewma(b.T_meas, cfg["lambda"])
    if name == "Linear-trend extrapolation (OLS)":
        def f(b):
            mu, sd = D.forecast_ols(b.T_meas, cfg["H"], cfg["W"])
            return D._exceed_prob(mu, sd, PLANT.T_trip)
        return f
    if name == "ARIMA(1,1,1)":
        def f(b):
            mu, sd = D.forecast_arima111(b.T_meas, cfg["H"], **fitted["arima"])
            return D._exceed_prob(mu, sd, PLANT.T_trip)
        return f
    if name == "BSTS-LLT on temperature (proposed)":
        sig = dict(fitted["llt_T"], sigma_trend=cfg["sigma_trend"])
        return lambda b: D.stat_llt_temperature(b.T_meas, cfg["H"], sig)[0]
    if name == "BSTS-LLT + DT energy balance (proposed)":
        sig = dict(fitted["llt_flow"], sigma_trend=cfg["sigma_trend"])
        return lambda b: D.stat_llt_dt(b.m_meas, b.P_meas, cfg["H"], sig)[0]
    raise ValueError(name)


def main():
    t0 = time.time()
    e1meta = json.loads((OUT / "E1_meta.json").read_text())
    e2meta = json.loads((OUT / "E2_meta.json").read_text())
    oc = e2meta["selected"]["OC-SVM (physics features, Eq. 3)"]
    rows = []
    for ik, k in enumerate(K_GRID):
        noise = dataclasses.replace(NOISE, sigma_T=NOISE.sigma_T * k, sigma_m_rel=NOISE.sigma_m_rel * k,
                                    sigma_P_rel=NOISE.sigma_P_rel * k)
        sd = SEED0 + 1000 * ik
        fit = simulate("S6_nominal", 1, seed=sd + 999, noise=noise, duration=8 * 3600)
        fitted = dict(arima=D.fit_arima111(fit.T_meas[0]), llt_T=D.fit_llt_mle(fit.T_meas[0]),
                      llt_flow=D.fit_llt_mle(fit.m_meas[0] / PLANT.m0))
        val = {s: simulate(s, N_VAL, seed=sd + 100 + i, noise=noise) for i, s in enumerate(BREACH + NOBREACH)}
        val["S7_sensor_drift"] = simulate("S7_sensor_drift", N_VAL, seed=sd + 150, noise=noise)
        test = {s: simulate(s, N_TEST, seed=sd + 200 + i, noise=noise) for i, s in enumerate(SCENARIOS)}

        # ---- early warning (E1 protocol)
        for name in E1_METHODS:
            fn = stat_fn(name, e1meta["selected"][name]["cfg"], fitted)
            thr = calibrate([fn(val[s]) for s in NOBREACH])
            for s in SCENARIOS:
                b = test[s]
                o = outcome(b, D.first_alarm(fn(b), thr, b.t))
                r = dict(noise_factor=k, task="early warning", method=name, scenario=s, n=N_TEST)
                if "lead" in o:
                    kk = int(o["early"].sum())
                    r.update(rate=kk / N_TEST, rate_ci_lo=wilson(kk, N_TEST)[0], rate_ci_hi=wilson(kk, N_TEST)[1],
                             time_median_min=np.nanmedian(o["lead"]) / 60 if kk else np.nan)
                else:
                    kk = int(o["fa"].sum())
                    r.update(rate=kk / N_TEST, rate_ci_lo=wilson(kk, N_TEST)[0], rate_ci_hi=wilson(kk, N_TEST)[1])
                rows.append(r)
        print(f"k={k}: early warning done ({time.time()-t0:.0f}s)")

        # ---- anomaly detection (E2 protocol, physics-feature OC-SVM with the selected nu, gamma)
        train = [simulate("S6_nominal", 40, seed=sd + 900, noise=noise),
                 simulate("S5_load_follow", 40, seed=sd + 901, noise=noise)]
        det = A.OCSVMDetector(["T", "m", "P", "dTdt", "r"], oc["nu"], oc["gamma"]).fit([A.features(b)[0] for b in train])
        Fval = {s: A.features(val[s])[0] for s in A.NORMAL}
        det.thr = A.calibrate([det.score(Fval[s]) for s in A.NORMAL])
        for s in SCENARIOS:
            F, tt = A.features(test[s])
            ta = A.first_time(det.flags(F), tt)
            b = test[s]
            r = dict(noise_factor=k, task="anomaly detection", method="OC-SVM (physics features, Eq. 3)", scenario=s, n=N_TEST)
            if s in A.NORMAL:
                kk = int(np.isfinite(ta).sum())
            else:
                det_ok = np.isfinite(ta) & (ta >= b.t_fault)
                kk = int(det_ok.sum())
                r.update(time_median_min=np.nanmedian(np.where(det_ok, ta - b.t_fault, np.nan)) / 60 if kk else np.nan)
            r.update(rate=kk / N_TEST, rate_ci_lo=wilson(kk, N_TEST)[0], rate_ci_hi=wilson(kk, N_TEST)[1])
            rows.append(r)
        print(f"k={k}: anomaly detection done ({time.time()-t0:.0f}s)")

    res = pd.DataFrame(rows)
    res.to_csv(OUT / "E5_noise_sensitivity.csv", index=False)
    meta = dict(k_grid=K_GRID, base_noise=dataclasses.asdict(NOISE), n_val=N_VAL, n_test=N_TEST, fa_budget=FA_BUDGET,
                seed_offset=SEED0, runtime_s=time.time() - t0,
                note="rate = early-warning rate (S1-S3), false-alarm rate (S4-S7, E1) or run detection rate / "
                     "false-alarm rate (E2); time = median lead before breach (E1) or detection delay after onset (E2)")
    (OUT / "E5_meta.json").write_text(json.dumps(meta, indent=2))
    piv = res.pivot_table(index=["task", "method", "scenario"], columns="noise_factor", values="rate")
    print(piv.round(3).to_string())
    print(res.pivot_table(index=["task", "method", "scenario"], columns="noise_factor", values="time_median_min").round(2).to_string())


if __name__ == "__main__":
    main()
