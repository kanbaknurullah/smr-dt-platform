"""
Experiment E2 - hybrid anomaly detection (rule envelope + one-class SVM, manuscript Algorithm 1)
and the contribution of the physics-informed features (manuscript Eqs. 3-5).

Normal operation for training = nominal (S6) and load-following (S5) runs; anomalies = S1-S4 (flow
faults, including the sub-threshold one) and S7 (temperature-sensor drift).
Each data-driven detector's decision threshold is calibrated on validation runs so that at most
5 % of NORMAL validation runs (S5, S6) raise any alarm (same run-level budget as E1); (nu, gamma)
are then chosen to maximise validation recall. All reported numbers come from the disjoint test
runs (same seeds as E1). An alarm requires the score to exceed the threshold for 6 consecutive
evaluations (evaluated every 5 s => 30 s persistence).
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler
from sklearn.svm import OneClassSVM

from smr_model import PLANT, SCENARIOS, simulate, dt_expected_temperature, WARMUP_S

OUT = Path(__file__).resolve().parents[1] / "results"
STEP = 5          # evaluation stride [s]
PERSIST = 6       # consecutive flags required
FA_BUDGET = 0.05
MA = 30           # moving-average window for features [s]
NORMAL = ["S5_load_follow", "S6_nominal"]
ANOM = ["S1_LOFA_slow", "S2_LOFA_fast", "S3_LOFA_step", "S4_subthreshold", "S7_sensor_drift"]


def movavg(x, w=MA):
    c = np.cumsum(np.pad(x, ((0, 0), (w, 0)), mode="edge"), axis=1)
    return (c[:, w:] - c[:, :-w]) / w


def features(b):
    T = movavg(b.T_meas)
    m = movavg(b.m_meas) / PLANT.m0
    P = movavg(b.P_meas) / PLANT.P0
    dTdt = np.zeros_like(T)
    dTdt[:, 60:] = (T[:, 60:] - T[:, :-60]) / 60.0                       # Eq. 4, dt = 60 s
    r = T - movavg(dt_expected_temperature(b.m_meas, b.P_meas))          # Eq. 5 residual
    idx = np.arange(WARMUP_S, b.T_meas.shape[1], STEP)
    F = dict(T=T[:, idx], m=m[:, idx], P=P[:, idx], dTdt=dTdt[:, idx], r=r[:, idx])
    return F, b.t[idx]


def stack(F, keys):
    return np.stack([F[k] for k in keys], axis=-1)       # (runs, n_eval, n_feat)


def rule_flags(F):
    raw = (F["T"] > PLANT.T_trip) | (F["m"] < 0.85) | (F["P"] > 1.10)
    return persist(raw)


def residual_flags(F, k):
    return persist_score(np.abs(F["r"])) >= k


def persist_score(score, k=PERSIST):
    """Rolling minimum over k evaluations: exceeds a threshold iff k consecutive scores do."""
    out = score.copy()
    for s_ in range(1, k):
        out[:, s_:] = np.minimum(out[:, s_:], score[:, :-s_])
        out[:, :s_] = -np.inf
    return out


def calibrate(scores_normal):
    mx = np.concatenate([persist_score(sc).max(axis=1) for sc in scores_normal])
    return float(np.nextafter(np.quantile(mx, 1 - FA_BUDGET, method="higher"), np.inf))


def persist(flags, k=PERSIST):
    out = flags.copy()
    for s in range(1, k):
        out[:, s:] &= flags[:, :-s]
        out[:, :s] = False
    return out


def first_time(flags, tt):
    i = np.argmax(flags, axis=1)
    return np.where(flags.any(axis=1), tt[i], np.nan)


class OCSVMDetector:
    def __init__(self, keys, nu, gamma):
        self.keys, self.nu, self.gamma = keys, nu, gamma

    def fit(self, Fs, n_max=6000, seed=0):
        X = np.concatenate([stack(F, self.keys).reshape(-1, len(self.keys)) for F in Fs])
        rng = np.random.default_rng(seed)
        X = X[rng.choice(len(X), size=min(n_max, len(X)), replace=False)]
        self.sc = StandardScaler().fit(X)
        self.svm = OneClassSVM(kernel="rbf", nu=self.nu, gamma=self.gamma).fit(self.sc.transform(X))
        return self

    def score(self, F):
        X = stack(F, self.keys)
        sh = X.shape[:2]
        return -self.svm.decision_function(self.sc.transform(X.reshape(-1, X.shape[-1]))).reshape(sh)

    def flags(self, F):
        return persist_score(self.score(F)) >= self.thr


def evaluate(name, flags_by_s, tt, batches, rows, store):
    for s, fl in flags_by_s.items():
        b = batches[s]
        al = fl
        ta = first_time(al, tt)
        store[(name, s)] = ta
        active = tt[None, :] >= np.nan_to_num(b.t_fault, nan=np.inf)[:, None]
        row = dict(method=name, scenario=s, n=len(ta))
        if s in NORMAL:
            row.update(sample_FAR=al.mean(), run_FA_rate=np.isfinite(ta).mean())
        else:
            pre = np.isfinite(ta) & (ta < b.t_fault)
            det = np.isfinite(ta) & ~pre
            row.update(run_detection_rate=det.mean(), pre_onset_alarm_rate=pre.mean(),
                       delay_median_min=np.nanmedian(np.where(det, ta - b.t_fault, np.nan)) / 60 if det.any() else np.nan,
                       delay_q25_min=np.nanpercentile(np.where(det, ta - b.t_fault, np.nan), 25) / 60 if det.any() else np.nan,
                       delay_q75_min=np.nanpercentile(np.where(det, ta - b.t_fault, np.nan), 75) / 60 if det.any() else np.nan,
                       sample_recall_active=al[active].mean(), sample_FAR_pre_onset=al[~active].mean())
        rows.append(row)


def main():
    t0 = time.time()
    val = {s: simulate(s, 60, seed=1000 + i) for i, s in enumerate(["S1_LOFA_slow", "S2_LOFA_fast", "S3_LOFA_step",
                                                                    "S4_subthreshold", "S5_load_follow", "S6_nominal"])}
    val["S7_sensor_drift"] = simulate("S7_sensor_drift", 60, seed=1500)
    train = [simulate("S6_nominal", 40, seed=900), simulate("S5_load_follow", 40, seed=901)]
    test = {s: simulate(s, 200, seed=2000 + i) for i, s in enumerate(SCENARIOS)}

    Ftr = [features(b)[0] for b in train]
    Fval = {s: features(b) for s, b in val.items()}
    Ftest = {s: features(b) for s, b in test.items()}
    tt = Ftest["S6_nominal"][1]
    print(f"features ready ({time.time()-t0:.0f}s)")

    # residual threshold for the residual-only ablation: 99th percentile on normal training data
    k_res = calibrate([np.abs(Fval[s][0]["r"]) for s in NORMAL])

    raw_keys = ["T", "m", "P"]
    phys_keys = ["T", "m", "P", "dTdt", "r"]
    selected = {}
    for label, keys in [("OC-SVM (raw T, m, P)", raw_keys), ("OC-SVM (physics features, Eq. 3)", phys_keys)]:
        best = None
        for nu in (0.001, 0.005, 0.01, 0.02):
            for gamma in (0.02, 0.05, 0.1, 0.2, 0.5):
                det = OCSVMDetector(keys, nu, gamma).fit(Ftr)
                det.thr = calibrate([det.score(Fval[s][0]) for s in NORMAL])
                far = np.mean(np.concatenate([det.flags(Fval[s][0]).any(axis=1) for s in NORMAL]))
                rec = []
                for s in ANOM:
                    F, tv = Fval[s]
                    al = det.flags(F)
                    act = tv[None, :] >= val[s].t_fault[:, None]
                    rec.append(al[act].mean())
                score = float(np.mean(rec))
                if best is None or score > best[0]:
                    best = (score, nu, gamma, far, det)
        selected[label] = best
        print(f"[val] {label}: nu={best[1]} gamma={best[2]} val run-FA={best[3]:.3f} "
              f"thr={best[4].thr:.4f} val recall={best[0]:.3f} ({time.time()-t0:.0f}s)")

    rows, store = [], {}
    evaluate("Rule envelope only", {s: rule_flags(F) for s, (F, _) in Ftest.items()}, tt, test, rows, store)
    evaluate("DT residual threshold only", {s: residual_flags(F, k_res) for s, (F, _) in Ftest.items()}, tt, test, rows, store)
    oc_raw = selected["OC-SVM (raw T, m, P)"][4]
    oc_phys = selected["OC-SVM (physics features, Eq. 3)"][4]
    fl_raw = {s: oc_raw.flags(F) for s, (F, _) in Ftest.items()}
    fl_phys = {s: oc_phys.flags(F) for s, (F, _) in Ftest.items()}
    evaluate("OC-SVM (raw T, m, P)", fl_raw, tt, test, rows, store)
    evaluate("OC-SVM (physics features, Eq. 3)", fl_phys, tt, test, rows, store)
    evaluate("Hybrid: rule OR OC-SVM physics (Alg. 1)",
             {s: rule_flags(Ftest[s][0]) | fl_phys[s] for s in Ftest}, tt, test, rows, store)

    # diagnostic value of the residual: fraction of alarmed samples in which the DT residual
    # (not the flow channel) is the dominant standardised deviation -> 'sensor' vs 'process' fault
    diag = []
    for s in ANOM:
        F, _ = Ftest[s]
        al = rule_flags(F) | fl_phys[s]
        z_r = np.abs(F["r"]) / np.std(np.concatenate([f["r"].ravel() for f in Ftr]))
        z_m = np.abs(F["m"] - 1) / np.std(np.concatenate([f["m"].ravel() for f in Ftr]))
        sensor_like = (z_r > z_m)[al]
        diag.append(dict(scenario=s, alarmed_samples=int(al.sum()),
                         share_attributed_to_sensor_residual=float(sensor_like.mean()) if al.any() else np.nan))

    res = pd.DataFrame(rows)
    res.to_csv(OUT / "E2_anomaly_test.csv", index=False)
    pd.DataFrame(diag).to_csv(OUT / "E2_fault_attribution.csv", index=False)
    np.savez_compressed(OUT / "E2_alarms.npz", **{f"{k[0]}|{k[1]}": v for k, v in store.items()})
    meta = dict(residual_threshold_C=k_res,
                selected={k: dict(nu=v[1], gamma=v[2], val_run_FA=v[3], val_recall=v[0], score_threshold=v[4].thr,
                                  n_support_vectors=int(v[4].svm.support_vectors_.shape[0]))
                          for k, v in selected.items()},
                step_s=STEP, persistence=PERSIST, moving_average_s=MA, runtime_s=time.time() - t0)
    (OUT / "E2_meta.json").write_text(json.dumps(meta, indent=2, default=float))
    print(res.to_string())
    print(pd.DataFrame(diag).to_string())
    print(json.dumps(meta, indent=1, default=float))


if __name__ == "__main__":
    main()
