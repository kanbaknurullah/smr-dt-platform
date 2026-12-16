"""Publication figures for the revised manuscript (single font family, sizes and palette)."""
from __future__ import annotations

import json
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import detectors as D
from smr_model import PLANT, simulate

ROOT = Path(__file__).resolve().parents[1]
RES, FIG = ROOT / "results", ROOT / "figures"
FIG.mkdir(exist_ok=True)

# one style for every figure ------------------------------------------------
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 8.5, "axes.titlesize": 9, "axes.labelsize": 8.5,
    "legend.fontsize": 7.5, "xtick.labelsize": 7.5, "ytick.labelsize": 7.5,
    "axes.spines.top": False, "axes.spines.right": False, "axes.linewidth": 0.6,
    "axes.grid": True, "grid.color": "#e4e3df", "grid.linewidth": 0.5, "axes.axisbelow": True,
    "lines.linewidth": 1.6, "savefig.dpi": 600, "savefig.bbox": "tight", "figure.dpi": 120,
})
INK, INK2, MUTED = "#0b0b0b", "#52514e", "#8a8984"
C = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
BASE_GREY = "#9a9994"

def f1(x: float) -> str:
    """One decimal, ties rounded up on the exact binary value: the same rule as the manuscript tables (JavaScript toFixed)."""
    return str(Decimal(float(x)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


SHORT = {
    "RPS trip (T >= 320 degC)": "RPS trip (T ≥ 320 °C)",
    "Pre-trip alarm (fixed level)": "Pre-trip alarm",
    "EWMA chart": "EWMA chart",
    "CUSUM chart": "CUSUM chart",
    "Linear-trend extrapolation (OLS)": "OLS trend extrapolation",
    "ARIMA(1,1,1)": "ARIMA(1,1,1)",
    "BSTS-LLT on temperature (proposed)": "BSTS-T (proposed)",
    "BSTS-LLT + DT energy balance (proposed)": "BSTS-DT (proposed)",
    "Probabilistic LSTM": "Probabilistic LSTM",
}
SCN = {"S1_LOFA_slow": "S1 gradual pump degradation", "S2_LOFA_fast": "S2 pump coast-down",
       "S3_LOFA_step": "S3 abrupt partial loss of flow"}


def save(fig, name):
    fig.savefig(FIG / f"{name}.png")
    fig.savefig(FIG / f"{name}.pdf")
    plt.close(fig)


# ---------------------------------------------------------------------------
def fig_example_run():
    meta = json.loads((RES / "E1_meta.json").read_text())
    sel = meta["selected"]
    fitted = meta["fitted"]
    b = simulate("S1_LOFA_slow", 200, seed=2000)          # identical to test batch S1
    r = 3
    y = b.T_meas[r:r + 1]
    cfgT = sel["BSTS-LLT on temperature (proposed)"]
    H = cfgT["cfg"]["H"]
    sig = dict(fitted["llt_T"], sigma_trend=cfgT["cfg"]["sigma_trend"])
    m = D.LocalLinearTrend(sig["sigma_obs"], sig["sigma_level"], sig["sigma_trend"])
    filt = m.filter(y)
    alarms = np.load(RES / "E1_alarms.npz")
    ta = {k: float(alarms[f"{k}|S1_LOFA_slow"][r]) for k in
          ["Pre-trip alarm (fixed level)", "Linear-trend extrapolation (OLS)",
           "BSTS-LLT on temperature (proposed)", "BSTS-LLT + DT energy balance (proposed)"]}
    t_alarm = ta["BSTS-LLT on temperature (proposed)"]
    k0 = int(t_alarm)
    hs = np.arange(1, H + 1)
    mean = np.array([m.predictive(tuple(a[:, k0:k0 + 1] for a in filt), h)[0][0, 0] for h in hs])
    sd = np.array([m.predictive(tuple(a[:, k0:k0 + 1] for a in filt), h)[1][0, 0] for h in hs])

    tm = b.t / 60
    fig, (ax, ax2) = plt.subplots(2, 1, figsize=(6.8, 4.6), sharex=True,
                                  gridspec_kw=dict(height_ratios=[2.2, 1], hspace=0.12))
    ax.plot(tm, y[0], color=BASE_GREY, lw=0.6, label="Measured outlet temperature")
    ax.plot(tm, b.T_true[r], color=INK, lw=1.2, label="True outlet temperature (0D model)")
    xf = (k0 + hs) / 60
    ax.fill_between(xf, mean - 1.96 * sd, mean + 1.96 * sd, color=C[0], alpha=0.18, lw=0,
                    label=f"BSTS-T 95 % predictive interval at alarm (H = {H // 60} min)")
    ax.plot(xf, mean, color=C[0], lw=1.6, ls="--", label="BSTS-T predictive mean")
    ax.axhline(PLANT.T_trip, color=INK2, lw=1.0, ls=(0, (4, 2)))
    ax.text(1, PLANT.T_trip + 0.6, "Trip set-point 320 °C", color=INK2, fontsize=7.5)
    ax.axvline(b.t_fault[r] / 60, color=MUTED, lw=0.8, ls=":")
    ax.text(b.t_fault[r] / 60 + 0.5, 297, "fault onset", color=INK2, fontsize=7.5)
    ax.axvline(b.t_breach[r] / 60, color=MUTED, lw=0.8, ls=":")
    ax.text(b.t_breach[r] / 60 + 0.5, 297, "physical trip\nthreshold crossed", color=INK2, fontsize=7.5)
    ax.set_ylabel("Core outlet temperature (°C)")
    ax.set_ylim(294, 336)
    ax.legend(loc="upper left", frameon=False)

    # flow channel + alarm markers
    ax2.plot(tm, b.m_meas[r] / PLANT.m0 * 100, color=BASE_GREY, lw=0.6)
    ax2.plot(tm, b.m_true[r] / PLANT.m0 * 100, color=INK, lw=1.2)
    ax2.set_ylabel("Primary flow (% nominal)")
    ax2.set_xlabel("Time (min)")
    ax2.set_ylim(55, 108)
    marks = [("Pre-trip alarm (fixed level)", BASE_GREY, "s"), ("Linear-trend extrapolation (OLS)", C[3], "D"),
             ("BSTS-LLT on temperature (proposed)", C[0], "o"), ("BSTS-LLT + DT energy balance (proposed)", C[2], "^")]
    for i, (k, col, mk) in enumerate(marks):
        x = ta[k] / 60
        for a in (ax, ax2):
            a.axvline(x, color=col, lw=0.9, alpha=0.9)
        ax2.plot([x], [103 - i * 0], marker=mk, color=col, ms=6, mec="white", mew=0.8,
                 label=f"{SHORT[k]}: {f1((b.t_breach[r] - ta[k]) / 60)} min lead", ls="none")
    ax2.legend(loc="upper center", bbox_to_anchor=(0.5, -0.42), frameon=False, ncol=2,
               handletextpad=0.3, columnspacing=1.2, title="Alarm time and lead before the trip threshold is crossed",
               title_fontsize=7.5)
    ax.set_xlim(0, 120)
    save(fig, "Fig5_example_S1_run")


def fig_lead_dotplot():
    d = pd.read_csv(RES / "E1_early_warning_test.csv")
    methods = ["RPS trip (T >= 320 degC)", "Pre-trip alarm (fixed level)", "EWMA chart",
               "ARIMA(1,1,1)", "Linear-trend extrapolation (OLS)"]
    if (RES / "E1b_lstm_test.csv").exists():                      # deep-learning baseline (run_lstm.py)
        d = pd.concat([d, pd.read_csv(RES / "E1b_lstm_test.csv")], ignore_index=True)
        methods.append("Probabilistic LSTM")
    methods += ["BSTS-LLT on temperature (proposed)", "BSTS-LLT + DT energy balance (proposed)"]
    fig, axes = plt.subplots(1, 3, figsize=(7.0, 2.9), sharey=True, gridspec_kw=dict(wspace=0.08))
    for ax, s in zip(axes, SCN):
        x = d[d.scenario == s].set_index("method")
        for i, mth in enumerate(methods):
            row = x.loc[mth]
            prop = "proposed" in mth
            col = C[0] if prop else BASE_GREY
            if np.isfinite(row.lead_median_min):
                ax.plot([row.lead_q25_min, row.lead_q75_min], [i, i], color=col, lw=2.2, solid_capstyle="round")
                ax.plot([row.lead_median_min], [i], "o", color=col, ms=6, mec="white", mew=0.9)
                ax.text(row.lead_median_min, i + 0.3,
                        f1(row.lead_median_min), fontsize=6.8, color=INK2, ha="center")
        onset = x.iloc[0].onset_to_breach_median_min
        ax.axvline(onset, color=MUTED, lw=0.8, ls=":")
        ax.set_title(SCN[s], loc="left", fontsize=8.5)
        ax.set_xlabel("Lead time before trip (min)")
        xmax = max(onset, np.nanmax(x.loc[methods].lead_q75_min.values)) * 1.15
        ax.set_xlim(0, xmax)
        ax.text(onset, len(methods) - 0.4, "onset→trip", fontsize=6.5, color=INK2, ha="right")
    axes[0].set_yticks(range(len(methods)), [SHORT[m] for m in methods])
    axes[0].set_ylim(-0.6, len(methods) - 0.2)
    for a in axes:
        a.grid(axis="y", visible=False)
    save(fig, "Fig6_lead_time_by_scenario")


def fig_tradeoff():
    c = pd.read_csv(RES / "E1_tradeoff_curves.csv")
    meth = [("Pre-trip alarm (fixed level)", BASE_GREY), ("ARIMA(1,1,1)", C[3]),
            ("Linear-trend extrapolation (OLS)", C[1]),
            ("BSTS-LLT on temperature (proposed)", C[0]), ("BSTS-LLT + DT energy balance (proposed)", C[2])]
    fig, ax = plt.subplots(figsize=(4.4, 3.1))
    for mth, col in meth:
        x = c[c.method == mth].sort_values("false_alarm_rate")
        ax.plot(x.false_alarm_rate * 100, x.mean_lead_min, color=col, lw=1.8, label=SHORT[mth])
    ax.axvline(5, color=MUTED, lw=0.8, ls=":")
    ax.text(5.6, 0.5, "5 % budget", fontsize=7, color=INK2)
    ax.set_xlabel("Runs without a trip that raise an alarm (%)")
    ax.set_ylabel("Mean lead time over S1–S3 (min)")
    ax.set_xlim(0, 40)
    ax.legend(frameon=False, loc="lower right")
    save(fig, "Fig7_false_alarm_lead_tradeoff")


def fig_literature():
    d = pd.read_csv(RES / "literature_classification.csv")
    d["year_c"] = d.year.clip(lower=2019)
    corr = {"Tao et al. (2025)": 2026, "Ndum et al. (2025)": 2026}
    d["year_c"] = [corr.get(r, y) for r, y in zip(d.ref_label, d.year_c)]
    d["grp"] = np.where(d.integration_level == "DT+AI", "DT + AI",
                        np.where(d.uses_blockchain == "Y", "Blockchain only", "Single technology (DT, AI or ROM)"))
    years = list(range(2019, 2027))
    groups = [("Single technology (DT, AI or ROM)", BASE_GREY), ("DT + AI", C[0]), ("Blockchain only", C[1])]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.2, 2.8), gridspec_kw=dict(width_ratios=[1.2, 1], wspace=0.85))
    bottom = np.zeros(len(years))
    for g, col in groups:
        v = np.array([((d.year_c == y) & (d.grp == g)).sum() for y in years])
        a1.bar(years, v, bottom=bottom, color=col, width=0.72, label=g, edgecolor="white", linewidth=1)
        bottom += v
    a1.set_xticks(years, [f"'{str(y)[2:]}" if y < 2026 else "'26*" for y in years])
    a1.set_ylim(0, 17)
    a1.set_ylabel("Studies (n = 46)")
    a1.set_title("(a) Reviewed studies by year and integration level", loc="left")
    a1.legend(frameon=False, loc="upper left", fontsize=7)
    a1.grid(axis="x", visible=False)

    order = ["conceptual only", "simulation/benchmark code", "experimental testbed/lab",
             "mixed sim+real", "real plant/reactor operational data"]
    lab = ["Conceptual", "Simulation / benchmark", "Lab / testbed", "Mixed sim + measured", "Measured plant data"]
    smr = d.SMR_or_advanced_reactor_specific == "Y"
    v1 = [((d.validation_type == o) & smr).sum() for o in order]
    v2 = [((d.validation_type == o) & ~smr).sum() for o in order]
    yy = np.arange(len(order))
    a2.barh(yy, v1, color=C[0], height=0.62, label="SMR / advanced reactor", edgecolor="white", linewidth=1)
    a2.barh(yy, v2, left=v1, color=BASE_GREY, height=0.62, label="Large LWR / other", edgecolor="white", linewidth=1)
    for i in range(len(order)):
        a2.text(v1[i] + v2[i] + 0.4, i, str(v1[i] + v2[i]), va="center", fontsize=7, color=INK2)
    a2.set_yticks(yy, lab)
    a2.set_xlabel("Studies")
    a2.set_title("(b) Validation evidence", loc="left")
    a2.legend(frameon=False, loc="lower right")
    a2.grid(axis="y", visible=False)
    save(fig, "Fig2_literature_trends")


def fig_blockchain():
    p = RES / "E3_besu_qbft.json"
    if not p.exists():
        print("E3 results missing; skipping blockchain figure")
        return
    e3 = json.loads(p.read_text())
    sep = pd.read_csv(ROOT.parent / "backend" / "blockchain_metrics.csv")
    bes = pd.read_csv(RES / "E3_besu_sequential.csv")
    bes = bes[bes.ok.astype(str).str.lower() == "true"]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.0, 2.8), gridspec_kw=dict(wspace=0.32))
    for vals, col, lab in [(sep.totalLatencyMs / 1000, C[1], f"Sepolia (public), n = {len(sep)}"),
                           (bes.total_ms / 1000, C[0], f"Besu QBFT (permissioned), n = {len(bes)}")]:
        x = np.sort(vals.values)
        a1.step(x, np.arange(1, len(x) + 1) / len(x), where="post", color=col, lw=1.8, label=lab)
    a1.set_xscale("log")
    a1.set_xticks([1, 2, 5, 10, 20, 50], ["1", "2", "5", "10", "20", "50"])
    a1.minorticks_off()
    a1.set_xlabel("End-to-end notarisation latency (s, log scale)")
    a1.set_ylabel("Cumulative share of batches")
    a1.set_title("(a) Sequential notarisation latency", loc="left")
    a1.text(2.9, 0.75, f"Besu QBFT\n(permissioned)\nn = {len(bes)}", color=INK2, fontsize=7, va="top")
    a1.text(24, 0.62, f"Sepolia\n(public)\nn = {len(sep)}", color=INK2, fontsize=7, va="top")

    L = pd.DataFrame([dict(offered=r["offered_tps"], achieved=r["achieved_tps"],
                           p50=r["latency_ms"]["p50"] / 1000, p95=r["latency_ms"]["p95"] / 1000)
                      for r in e3["B2_load"]])
    a2.plot(L.offered, L.p50, "o-", color=C[0], ms=5, mec="white", label="median latency")
    a2.plot(L.offered, L.p95, "s--", color=C[0], ms=4.5, mec="white", alpha=0.7, label="95th percentile")
    a2.set_xscale("log")
    a2.set_xlabel("Offered load (notarisation tx/s, log scale)")
    a2.set_ylabel("Latency (s)")
    a2.set_title("(b) Besu QBFT latency under load", loc="left")
    for _, r in L.iterrows():
        a2.text(r.offered * (0.8 if r.offered > 150 else 1), r.p50 - 0.13, f"{r.achieved:.0f}/s", fontsize=6.3, color=INK2, ha="right" if r.offered > 150 else "center")
    a2.legend(frameon=False, loc="upper left")
    a2.set_ylim(1.0, 3.0)
    save(fig, "Fig8_blockchain_latency")


def fig_noise_sensitivity():
    p = RES / "E5_noise_sensitivity.csv"
    if not p.exists():
        print("E5 results missing; skipping noise-sensitivity figure")
        return
    d = pd.read_csv(p)
    d = d[d.task == "early warning"]
    meth = [("Pre-trip alarm (fixed level)", BASE_GREY, "s"), ("EWMA chart", C[4], "v"), ("ARIMA(1,1,1)", C[3], "D"),
            ("Linear-trend extrapolation (OLS)", C[1], "P"), ("BSTS-LLT on temperature (proposed)", C[0], "o"),
            ("BSTS-LLT + DT energy balance (proposed)", C[2], "^")]
    fig, axes = plt.subplots(1, 3, figsize=(7.0, 2.6), gridspec_kw=dict(wspace=0.28))
    for ax, s in zip(axes, SCN):
        for mth, col, mk in meth:
            x = d[(d.method == mth) & (d.scenario == s)].sort_values("noise_factor")
            y = np.where(x.rate >= 0.5, x.time_median_min, np.nan)          # median only if most runs warned
            ax.plot(x.noise_factor, y, marker=mk, color=col, ms=4.5, mec="white", mew=0.6, lw=1.4, label=SHORT[mth])
        ax.set_title({"S1_LOFA_slow": "S1 gradual degradation", "S2_LOFA_fast": "S2 coast-down",
                      "S3_LOFA_step": "S3 abrupt loss of flow"}[s], loc="left", fontsize=8.5)
        ax.set_xticks([0.5, 1, 2, 3], ["0.5×", "1×", "2×", "3×"])
        ax.set_xlabel("Sensor-noise multiplier")
        ax.set_ylim(bottom=0)
    axes[0].set_ylabel("Median lead time before trip (min)")
    axes[1].legend(loc="upper center", bbox_to_anchor=(0.5, -0.3), ncol=3, frameon=False)
    save(fig, "Fig9_noise_sensitivity")


if __name__ == "__main__":
    fig_example_run()
    fig_lead_dotplot()
    fig_tradeoff()
    fig_blockchain()
    fig_noise_sensitivity()
    print("figures written to", FIG)
