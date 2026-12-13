"""
Experiment E1b - probabilistic LSTM forecaster as a deep-learning baseline for early warning.

Model   : one-layer LSTM (64 units) on the last 10 min of 10-s block means of outlet temperature,
          primary flow and thermal power; a linear head returns, for horizons H in {60, 300, 600, 900} s,
          the mean and variance of the change in measured outlet temperature (Gaussian negative
          log-likelihood loss, i.e. a heteroscedastic "deep Gaussian" forecaster).
Training: 40 runs of each scenario S1-S6 (seeds 3000+i, disjoint from E1 fit, validation and test).
          Unlike BSTS, ARIMA and OLS, which see only nominal data, the LSTM is trained on examples of the
          loss-of-flow transients themselves; the comparison therefore favours the LSTM. S7 (sensor drift)
          is never seen in training.
Protocol: identical to E1. The exceedance probability P(T_{t+H} >= 320 degC) is evaluated every 10 s;
          H and the alarm threshold are chosen on the E1 validation runs (equal 5 % false-alarm budget on
          S4-S6, maximum mean lead time on S1-S3); all numbers come from the E1 test runs.

Output: results/E1b_lstm_test.csv, results/E1b_lstm_calibration.csv, results/E1b_lstm_meta.json
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from scipy.stats import norm

import detectors as D
from run_prognostics import BREACH, NOBREACH, N_VAL, N_TEST, outcome, calibrate, wilson, boot_median
from smr_model import PLANT, SCENARIOS, simulate, WARMUP_S

OUT = Path(__file__).resolve().parents[1] / "results"
BLK = 10                      # block length [s]
L = 60                        # input window [blocks] = 10 min
HS = [60, 300, 600, 900]      # forecast horizons [s]
torch.manual_seed(0)
np.random.seed(0)
torch.set_num_threads(8)


def blocks(b):
    """10-s block means of the normalised inputs; returns (runs, n_blocks, 3) and block-mean T."""
    n = b.T_meas.shape[1] // BLK
    r = lambda x: x[:, : n * BLK].reshape(x.shape[0], n, BLK).mean(axis=2)
    T = r(b.T_meas)
    X = np.stack([T - PLANT.T0, 10 * (r(b.m_meas) / PLANT.m0 - 1), 10 * (r(b.P_meas) / PLANT.P0 - 1)], axis=-1)
    return X.astype(np.float32), T


def windows(X, j_idx):
    """Input windows ending at block indices j_idx (inclusive) for all runs: (runs*len(j), L, 3)."""
    idx = j_idx[:, None] + np.arange(-L + 1, 1)[None, :]
    return X[:, idx, :].reshape(-1, L, X.shape[-1])


class Net(torch.nn.Module):
    def __init__(self, h=64):
        super().__init__()
        self.lstm = torch.nn.LSTM(3, h, batch_first=True)
        self.head = torch.nn.Linear(h, 2 * len(HS))

    def forward(self, x):
        z, _ = self.lstm(x)
        o = self.head(z[:, -1])
        mu, s = o[:, : len(HS)], o[:, len(HS):]
        return mu, torch.nn.functional.softplus(s) + 1e-3


def train_set():
    Xs, Ys = [], []
    maxH = max(HS) // BLK
    for i, s in enumerate(BREACH + NOBREACH):
        b = simulate(s, 40, seed=3000 + i)
        X, _ = blocks(b)
        T = b.T_meas
        j = np.arange(WARMUP_S // BLK - 1, X.shape[1] - maxH - 1)
        t_end = (j + 1) * BLK - 1                                        # last second of block j
        Xs.append(windows(X, j))
        tgt = np.stack([T[:, t_end + H] - T[:, t_end] for H in HS], axis=-1)   # change in measured T
        Ys.append(tgt.reshape(-1, len(HS)).astype(np.float32))
    return np.concatenate(Xs), np.concatenate(Ys)


def fit(X, Y, epochs=12, bs=1024):
    net = Net()
    opt = torch.optim.Adam(net.parameters(), lr=2e-3)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, epochs)
    Xt, Yt = torch.from_numpy(X), torch.from_numpy(Y)
    loss_f = torch.nn.GaussianNLLLoss()
    g = torch.Generator().manual_seed(0)
    hist = []
    for ep in range(epochs):
        perm = torch.randperm(len(Xt), generator=g)
        tot = 0.0
        net.train()
        for k in range(0, len(Xt), bs):
            ii = perm[k: k + bs]
            mu, sd = net(Xt[ii])
            loss = loss_f(mu, Yt[ii], sd ** 2)
            opt.zero_grad(); loss.backward(); opt.step()
            tot += loss.item() * len(ii)
        sched.step()
        hist.append(tot / len(Xt))
        print(f"  epoch {ep+1}: NLL {hist[-1]:.4f}")
    return net.eval(), hist


@torch.no_grad()
def predict(net, b):
    """Forecast mean and sd of measured T at t+H for every block end t; returns arrays (runs, n_blocks, |HS|)."""
    X, _ = blocks(b)
    j = np.arange(L - 1, X.shape[1])
    W = torch.from_numpy(windows(X, j))
    mus, sds = [], []
    for k in range(0, len(W), 16384):
        m, s = net(W[k: k + 16384])
        mus.append(m.numpy()); sds.append(s.numpy())
    mu = np.concatenate(mus).reshape(X.shape[0], len(j), len(HS))
    sd = np.concatenate(sds).reshape(X.shape[0], len(j), len(HS))
    t_end = (j + 1) * BLK - 1
    mu = mu + b.T_meas[:, t_end][:, :, None]
    return mu, sd, t_end


def stat_full(b, pred, hi):
    """Per-second statistic array (held constant between 10-s evaluations) for D.first_alarm."""
    mu, sd, t_end = pred
    p = norm.sf(PLANT.T_trip, loc=mu[:, :, hi], scale=sd[:, :, hi])
    out = np.zeros_like(b.T_meas)
    for c, te in enumerate(t_end):
        out[:, te: te + BLK] = p[:, c: c + 1]
    return out


def main():
    t0 = time.time()
    X, Y = train_set()
    print(f"training windows: {len(X):,} ({time.time()-t0:.0f}s)")
    net, hist = fit(X, Y)
    print(f"trained ({time.time()-t0:.0f}s)")

    val = {s: simulate(s, N_VAL, seed=1000 + i) for i, s in enumerate(BREACH + NOBREACH)}
    test = {s: simulate(s, N_TEST, seed=2000 + i) for i, s in enumerate(SCENARIOS)}
    pv = {s: predict(net, b) for s, b in val.items()}
    best = None
    for hi, H in enumerate(HS):
        if H < 300:
            continue                                           # same horizon grid as the other forecasters
        st = {s: stat_full(val[s], pv[s], hi) for s in val}
        thr = calibrate([st[s] for s in NOBREACH])
        leads = [np.nan_to_num(outcome(val[s], D.first_alarm(st[s], thr, val[s].t))["lead"], nan=0).mean() for s in BREACH]
        fa = np.mean(np.concatenate([outcome(val[s], D.first_alarm(st[s], thr, val[s].t))["fa"] for s in NOBREACH]))
        print(f"[val] H={H}: thr={thr:.4g} mean lead={np.mean(leads)/60:.2f} min FA={fa:.3f}")
        if best is None or np.mean(leads) > best["score"]:
            best = dict(H=H, hi=hi, thr=float(thr), score=float(np.mean(leads)), val_fa=float(fa))

    rows, cal = [], []
    for s, b in test.items():
        pr = predict(net, b)
        ta = D.first_alarm(stat_full(b, pr, best["hi"]), best["thr"], b.t)
        o = outcome(b, ta)
        n = len(ta)
        row = dict(method="Probabilistic LSTM", scenario=s, n=n, threshold=best["thr"], config=json.dumps({"H": best["H"]}),
                   pre_onset_alarm_rate=o["pre_onset"].mean())
        if "lead" in o:
            k = int(o["early"].sum()); lo, hi_ = wilson(k, n); lm = o["lead"] / 60; blo, bhi = boot_median(lm)
            row.update(early_warning_rate=k / n, ew_ci_lo=lo, ew_ci_hi=hi_,
                       lead_median_min=np.nanmedian(lm) if k else np.nan,
                       lead_q25_min=np.nanpercentile(lm, 25) if k else np.nan,
                       lead_q75_min=np.nanpercentile(lm, 75) if k else np.nan,
                       lead_median_ci_lo=blo, lead_median_ci_hi=bhi,
                       lead_mean_incl_miss_min=np.nan_to_num(lm, nan=0).mean())
        else:
            k = int(o["fa"].sum()); lo, hi_ = wilson(k, n)
            row.update(false_alarm_rate=k / n, fa_ci_lo=lo, fa_ci_hi=hi_)
        rows.append(row)
        if s in ("S6_nominal", "S5_load_follow", "S1_LOFA_slow"):
            mu, sd, t_end = pr
            for hi, H in enumerate(HS[:3]):
                keep = (t_end >= WARMUP_S) & (t_end + H < b.T_meas.shape[1])
                m, sdd = mu[:, keep, hi], sd[:, keep, hi]
                truth = b.T_meas[:, t_end[keep] + H]
                z = (truth - m) / sdd
                crps = sdd * (z * (2 * norm.cdf(z) - 1) + 2 * norm.pdf(z) - 1 / np.sqrt(np.pi))
                cal.append(dict(H_s=H, scenario=s, model="Probabilistic LSTM", unit="degC",
                                PICP95=(np.abs(z) <= 1.96).mean(), mean_width_C=(2 * 1.96 * sdd).mean(),
                                RMSE_C=np.sqrt(((truth - m) ** 2).mean()), CRPS_C=crps.mean()))
    pd.DataFrame(rows).to_csv(OUT / "E1b_lstm_test.csv", index=False)
    pd.DataFrame(cal).to_csv(OUT / "E1b_lstm_calibration.csv", index=False)
    meta = dict(selected=best, train_windows=int(len(X)), epochs=len(hist), train_nll=hist, hidden=64, window_blocks=L,
                block_s=BLK, horizons_s=HS, torch=torch.__version__, runtime_s=time.time() - t0)
    (OUT / "E1b_lstm_meta.json").write_text(json.dumps(meta, indent=2))
    print(pd.DataFrame(rows).round(3).to_string())
    print(pd.DataFrame(cal).round(3).to_string())
    print(f"done in {time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
