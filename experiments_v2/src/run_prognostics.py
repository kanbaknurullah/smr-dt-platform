"""
Experiment E1 - probabilistic early warning of a high-outlet-temperature trip.

Protocol
  * fit set       : one 8-h nominal run (model fitting: ARIMA, LLT variances by MLE)
  * validation set: 100 runs per scenario S1-S6 (threshold + hyper-parameter selection)
  * test set      : 200 runs per scenario S1-S7 (all reported numbers), disjoint seeds
  * every detector's alarm threshold is calibrated on validation so that at most 5 % of
    validation runs WITHOUT a physical trip (S4-S6) raise an alarm (equal false-alarm budget);
    hyper-parameters maximise the mean validation lead time on S1-S3 under that budget.
  * lead time = t_breach - t_alarm, where t_breach is the first time the TRUE outlet temperature
    reaches the 320 degC trip set-point; an alarm before fault onset is a false alarm.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

import detectors as D
from smr_model import PLANT, SCENARIOS, simulate, WARMUP_S

OUT = Path(__file__).resolve().parents[1] / "results"
OUT.mkdir(exist_ok=True)

BREACH = ["S1_LOFA_slow", "S2_LOFA_fast", "S3_LOFA_step"]
NOBREACH = ["S4_subthreshold", "S5_load_follow", "S6_nominal"]
FA_BUDGET = 0.05
N_VAL, N_TEST = 100, 200
H_GRID = [300, 600, 900]


def make_sets():
    fit = simulate("S6_nominal", 1, seed=999, duration=8 * 3600)
    val = {s: simulate(s, N_VAL, seed=1000 + i) for i, s in enumerate(BREACH + NOBREACH)}
    test = {s: simulate(s, N_TEST, seed=2000 + i) for i, s in enumerate(SCENARIOS)}
    return fit, val, test


# ---------------------------------------------------------------------------
# Method definitions: name -> list of (config dict, stat function(batch) -> stat array)
# ---------------------------------------------------------------------------

def method_grid(fit):
    y_fit = fit.T_meas[0]
    arima = D.fit_arima111(y_fit)
    llt_T = D.fit_llt_mle(y_fit)
    llt_m = D.fit_llt_mle(fit.m_meas[0] / PLANT.m0)
    fitted = dict(arima=arima, llt_T=llt_T, llt_flow=llt_m)

    g = {}
    g["RPS trip (T >= 320 degC)"] = [({"fixed_threshold": PLANT.T_trip}, lambda b: D.stat_level(b.T_meas))]
    g["Pre-trip alarm (fixed level)"] = [({}, lambda b: D.stat_level(b.T_meas))]
    g["EWMA chart"] = [({"lambda": lam}, (lambda lam: lambda b: D.stat_ewma(b.T_meas, lam))(lam))
                       for lam in (0.01, 0.02, 0.05)]
    g["CUSUM chart"] = [({"k": k}, (lambda k: lambda b: D.stat_cusum(b.T_meas, k))(k)) for k in (0.5, 1.0)]

    def ols(W, H):
        def f(b):
            mu, sd = D.forecast_ols(b.T_meas, H, W)
            return D._exceed_prob(mu, sd, PLANT.T_trip)
        return f
    g["Linear-trend extrapolation (OLS)"] = [({"W": W, "H": H}, ols(W, H)) for W in (300, 600) for H in H_GRID]

    def ar(H):
        def f(b):
            mu, sd = D.forecast_arima111(b.T_meas, H, **arima)
            return D._exceed_prob(mu, sd, PLANT.T_trip)
        return f
    g["ARIMA(1,1,1)"] = [({"H": H}, ar(H)) for H in H_GRID]

    trend_grid_T = [1e-4, 3e-4, 1e-3, 3e-3]
    def llt(st, H):
        sig = dict(llt_T, sigma_trend=st)
        return lambda b: D.stat_llt_temperature(b.T_meas, H, sig)[0]
    g["BSTS-LLT on temperature (proposed)"] = [({"sigma_trend": st, "H": H}, llt(st, H))
                                              for st in trend_grid_T for H in H_GRID]

    trend_grid_m = [3e-6, 1e-5, 3e-5, 1e-4]
    def lltdt(st, H):
        sig = dict(llt_m, sigma_trend=st)
        return lambda b: D.stat_llt_dt(b.m_meas, b.P_meas, H, sig)[0]
    g["BSTS-LLT + DT energy balance (proposed)"] = [({"sigma_trend": st, "H": H}, lltdt(st, H))
                                                   for st in trend_grid_m for H in H_GRID]
    return g, fitted


# ---------------------------------------------------------------------------
# Scoring helpers
# ---------------------------------------------------------------------------

def outcome(b, t_alarm):
    """Per-run classification for a batch given first-alarm times."""
    pre_onset = np.isfinite(t_alarm) & np.isfinite(b.t_fault) & (t_alarm < b.t_fault)
    if np.isfinite(b.t_breach).any():
        early = np.isfinite(t_alarm) & ~pre_onset & (t_alarm < b.t_breach)
        lead = np.where(early, b.t_breach - t_alarm, np.nan)
        return dict(early=early, pre_onset=pre_onset, lead=lead)
    return dict(fa=np.isfinite(t_alarm), pre_onset=pre_onset)


def calibrate(stats_nb):
    mx = np.concatenate([D.max_stat(s) for s in stats_nb])
    q = np.quantile(mx, 1 - FA_BUDGET, method="higher")
    return np.nextafter(q, np.inf)


def wilson(k, n, z=1.96):
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    den = 1 + z ** 2 / n
    c = (p + z ** 2 / (2 * n)) / den
    h = z * np.sqrt(p * (1 - p) / n + z ** 2 / (4 * n ** 2)) / den
    return (max(0, c - h), min(1, c + h))


def boot_median(x, n_boot=2000, rng=np.random.default_rng(0)):
    x = x[np.isfinite(x)]
    if len(x) == 0:
        return (np.nan, np.nan)
    m = np.median(rng.choice(x, size=(n_boot, len(x)), replace=True), axis=1)
    return tuple(np.percentile(m, [2.5, 97.5]))


# ---------------------------------------------------------------------------

def main():
    t0 = time.time()
    fit, val, test = make_sets()
    grid, fitted = method_grid(fit)
    print("fitted:", json.dumps(fitted, indent=1, default=float))
    tt = val[BREACH[0]].t

    selected = {}
    for name, cfgs in grid.items():
        best = None
        for cfg, fn in cfgs:
            st = {s: fn(val[s]) for s in BREACH + NOBREACH}
            thr = cfg.get("fixed_threshold", None)
            if thr is None:
                thr = calibrate([st[s] for s in NOBREACH])
            leads = []
            for s in BREACH:
                o = outcome(val[s], D.first_alarm(st[s], thr, tt))
                leads.append(np.nan_to_num(o["lead"], nan=0.0).mean())
            fa = np.mean(np.concatenate([outcome(val[s], D.first_alarm(st[s], thr, tt))["fa"] for s in NOBREACH]))
            score = float(np.mean(leads))
            if best is None or score > best["score"]:
                best = dict(cfg=cfg, fn=fn, thr=float(thr), score=score, val_fa=float(fa))
        selected[name] = best
        print(f"[val] {name:42s} cfg={best['cfg']} thr={best['thr']:.6g} "
              f"mean lead={best['score']/60:.1f} min FA={best['val_fa']:.3f}  ({time.time()-t0:.0f}s)")

    # ------------------------------------------------------------------ test
    rows, alarms = [], {}
    for name, sel in selected.items():
        for s in SCENARIOS:
            b = test[s]
            stat = sel["fn"](b)
            ta = D.first_alarm(stat, sel["thr"], b.t)
            alarms[(name, s)] = ta
            o = outcome(b, ta)
            n = len(ta)
            row = dict(method=name, scenario=s, n=n, threshold=sel["thr"],
                       config=json.dumps(sel["cfg"]), pre_onset_alarm_rate=o["pre_onset"].mean())
            if "lead" in o:
                k = int(o["early"].sum())
                lo, hi = wilson(k, n)
                lead_min = o["lead"] / 60
                blo, bhi = boot_median(lead_min)
                row.update(early_warning_rate=k / n, ew_ci_lo=lo, ew_ci_hi=hi,
                           lead_median_min=np.nanmedian(lead_min) if k else np.nan,
                           lead_q25_min=np.nanpercentile(lead_min, 25) if k else np.nan,
                           lead_q75_min=np.nanpercentile(lead_min, 75) if k else np.nan,
                           lead_median_ci_lo=blo, lead_median_ci_hi=bhi,
                           lead_mean_incl_miss_min=np.nan_to_num(lead_min, nan=0).mean(),
                           onset_to_alarm_median_min=np.nanmedian((ta - b.t_fault)[o["early"]]) / 60 if k else np.nan,
                           onset_to_breach_median_min=np.nanmedian(b.t_breach - b.t_fault) / 60)
            else:
                k = int(o["fa"].sum())
                lo, hi = wilson(k, n)
                row.update(false_alarm_rate=k / n, fa_ci_lo=lo, fa_ci_hi=hi)
            rows.append(row)
    res = pd.DataFrame(rows)
    res.to_csv(OUT / "E1_early_warning_test.csv", index=False)

    # BSTS at the nominal (uncalibrated) p* = 0.95 used in the first submission, for transparency
    rows95 = []
    for name in ["BSTS-LLT on temperature (proposed)", "BSTS-LLT + DT energy balance (proposed)"]:
        sel = selected[name]
        for s in SCENARIOS:
            b = test[s]
            ta = D.first_alarm(sel["fn"](b), 0.95, b.t)
            o = outcome(b, ta)
            r = dict(method=name, scenario=s, threshold=0.95)
            if "lead" in o:
                r.update(early_warning_rate=o["early"].mean(), lead_median_min=np.nanmedian(o["lead"]) / 60)
            else:
                r.update(false_alarm_rate=o["fa"].mean())
            rows95.append(r)
    pd.DataFrame(rows95).to_csv(OUT / "E1_bsts_uncalibrated_p095.csv", index=False)

    # ------------------------------------------------------------------ trade-off curves (test)
    curves = []
    for name in ["Pre-trip alarm (fixed level)", "EWMA chart", "CUSUM chart",
                 "Linear-trend extrapolation (OLS)", "ARIMA(1,1,1)",
                 "BSTS-LLT on temperature (proposed)", "BSTS-LLT + DT energy balance (proposed)"]:
        fn = selected[name]["fn"]
        st_nb = {s: fn(test[s]) for s in NOBREACH}
        st_b = {s: fn(test[s]) for s in BREACH}
        mx = np.concatenate([D.max_stat(st_nb[s]) for s in NOBREACH])
        for q in np.linspace(0.0, 1.0, 41):
            thr = np.nextafter(np.quantile(mx, q, method="higher"), np.inf)
            fa = np.mean(mx >= thr)
            lead = np.mean([np.nan_to_num(outcome(test[s], D.first_alarm(st_b[s], thr, test[s].t))["lead"], nan=0).mean()
                            for s in BREACH]) / 60
            curves.append(dict(method=name, quantile=q, threshold=thr, false_alarm_rate=fa, mean_lead_min=lead))
    pd.DataFrame(curves).to_csv(OUT / "E1_tradeoff_curves.csv", index=False)

    # ------------------------------------------------------------------ predictive calibration
    cal = []
    for H in (60, 300, 600):
        for s in ("S6_nominal", "S5_load_follow", "S1_LOFA_slow"):
            b = test[s]
            y = b.T_meas
            preds = {
                "OLS (W=300)": D.forecast_ols(y, H, 300),
                "ARIMA(1,1,1)": D.forecast_arima111(y, H, **fitted["arima"]),
                "BSTS-LLT": D.stat_llt_temperature(y, H, dict(fitted["llt_T"],
                                                   sigma_trend=selected["BSTS-LLT on temperature (proposed)"]["cfg"]["sigma_trend"]))[1:],
            }
            idx = np.arange(WARMUP_S, y.shape[1] - H, 10)

            def score(mname, mu, sd, truth_full, unit, scale=1.0):
                m, sdd, truth = mu[:, idx] * scale, sd[:, idx] * scale, truth_full[:, idx + H] * scale
                inside = np.abs(truth - m) <= 1.96 * sdd
                z = (truth - m) / sdd
                crps = sdd * (z * (2 * D.norm.cdf(z) - 1) + 2 * D.norm.pdf(z) - 1 / np.sqrt(np.pi))
                cal.append(dict(H_s=H, scenario=s, model=mname, unit=unit, PICP95=inside.mean(),
                                mean_width_C=(2 * 1.96 * sdd).mean(), RMSE_C=np.sqrt(((truth - m) ** 2).mean()),
                                CRPS_C=crps.mean()))

            for mname, (mu, sd) in preds.items():
                score(mname, mu, sd, y, "degC")
            # BSTS-DT forecasts the relative primary flow; its interval is checked against the measured
            # flow H s later (width, RMSE and CRPS in % of nominal flow)
            sig_m = dict(fitted["llt_flow"],
                         sigma_trend=selected["BSTS-LLT + DT energy balance (proposed)"]["cfg"]["sigma_trend"])
            _, mu_m, sd_m = D.stat_llt_dt(b.m_meas, b.P_meas, H, sig_m)
            score("BSTS-DT (flow)", mu_m, sd_m, b.m_meas / PLANT.m0, "% of nominal flow", scale=100.0)
    pd.DataFrame(cal).to_csv(OUT / "E1_forecast_calibration.csv", index=False)

    # ------------------------------------------------------------------ computational cost
    b = test["S6_nominal"]
    sig = dict(fitted["llt_T"], sigma_trend=1e-3)
    m = D.LocalLinearTrend(sig["sigma_obs"], sig["sigma_level"], sig["sigma_trend"])
    one = b.T_meas[:1]
    t1 = time.perf_counter(); m.filter(one); t2 = time.perf_counter()
    cost = dict(llt_update_us_per_sample_single_stream=(t2 - t1) / one.shape[1] * 1e6)
    many = b.T_meas
    t1 = time.perf_counter(); m.filter(many); t2 = time.perf_counter()
    cost["llt_update_us_per_sample_per_stream_batched_200"] = (t2 - t1) / many.size * 1e6

    meta = dict(selected={k: dict(cfg=v["cfg"], thr=v["thr"], val_mean_lead_min=v["score"] / 60, val_fa=v["val_fa"])
                          for k, v in selected.items()},
                fitted=fitted, cost=cost, fa_budget=FA_BUDGET, n_val=N_VAL, n_test=N_TEST,
                plant=dict(T0=PLANT.T0, tau=PLANT.tau, m0=PLANT.m0, T_in=PLANT.T_in, T_trip=PLANT.T_trip),
                runtime_s=time.time() - t0)
    (OUT / "E1_meta.json").write_text(json.dumps(meta, indent=2, default=float))
    np.savez_compressed(OUT / "E1_alarms.npz", **{f"{k[0]}|{k[1]}": v for k, v in alarms.items()})
    print(res.to_string())
    print(json.dumps(cost, indent=1))
    print(f"done in {time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
