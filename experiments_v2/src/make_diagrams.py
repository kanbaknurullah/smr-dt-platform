"""Architecture (Fig. 1) and data-flow / sequence (Fig. 3) diagrams, same style as make_figures.py."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

FIG = Path(__file__).resolve().parents[1] / "figures"
FIG.mkdir(exist_ok=True)
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 7.5, "savefig.dpi": 600, "savefig.bbox": "tight"})
INK, INK2, MUTED = "#0b0b0b", "#52514e", "#8a8984"
BLUE, ORANGE, AQUA, YELLOW = "#2a78d6", "#eb6834", "#1baf7a", "#eda100"
FILL = {"phys": "#f1f0ec", "int": "#f1f0ec", "data": "#eaf2fc", "alg": "#eaf2fc", "app": "#e8f6f0", "chain": "#fdeee6"}


def box(ax, x, y, w, h, text, fc="#ffffff", ec=INK2, fs=6.8, bold=False, lw=0.8, ls="-"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.004,rounding_size=0.012",
                                fc=fc, ec=ec, lw=lw, ls=ls))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, color=INK,
            fontweight="bold" if bold else "normal", linespacing=1.25)


def arrow(ax, p, q, col=INK2, lw=0.9, style="-|>", ls="-", rad=0.0):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle=style, mutation_scale=7, color=col, lw=lw, ls=ls,
                                 connectionstyle=f"arc3,rad={rad}", shrinkA=1, shrinkB=1))


def path(ax, pts, col=INK2, lw=0.9, ls="-"):
    xs_, ys_ = zip(*pts[:-1])
    ax.plot(list(xs_) + [pts[-2][0]], list(ys_) + [pts[-2][1]], color=col, lw=lw, ls=ls, solid_capstyle="butt")
    arrow(ax, pts[-2], pts[-1], col=col, lw=lw, ls=ls)


def architecture():
    fig, ax = plt.subplots(figsize=(7.2, 5.6))
    ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
    L = [("Application layer", 0.835, 0.13, "app"), ("Algorithm layer", 0.44, 0.375, "alg"),
         ("Data layer", 0.30, 0.12, "data"), ("Interaction layer", 0.17, 0.11, "int"),
         ("Physical layer", 0.02, 0.13, "phys")]
    for name, y, h, k in L:
        ax.add_patch(FancyBboxPatch((0.0, y), 0.15, h, boxstyle="round,pad=0.003,rounding_size=0.01",
                                    fc=FILL[k], ec="none"))
        ax.add_patch(FancyBboxPatch((0.16, y), 0.84, h, boxstyle="round,pad=0.003,rounding_size=0.01",
                                    fc=FILL[k], ec="none", alpha=0.55))
        ax.text(0.075, y + h / 2, name, ha="center", va="center", fontsize=7.8, fontweight="bold", color=INK)

    # physical
    box(ax, 0.18, 0.045, 0.24, 0.085, "Plant sensors (1 Hz)\nT_out, ṁ, P_th,\npressure, flux proxy")
    box(ax, 0.45, 0.045, 0.24, 0.085, "SMR module(s)\nprimary loop: core,\npumps, steam generator")
    box(ax, 0.72, 0.045, 0.26, 0.085, "Safety I&C and RPS\n(trip T_out ≥ 320 °C)\nnot modified", ec=INK, lw=1.0)
    # interaction
    box(ax, 0.18, 0.19, 0.24, 0.07, "Historian / DAQ\n(OT, Level 2)")
    box(ax, 0.45, 0.19, 0.24, 0.07, "One-way data diode\n(no path into OT)", fc="#ffffff", ec=ORANGE, lw=1.2)
    box(ax, 0.72, 0.19, 0.26, 0.07, "Telemetry gateway\n(JSON, WebSocket)")
    # data
    box(ax, 0.18, 0.32, 0.24, 0.08, "Simulated training runs\nnominal (LLT, OC-SVM)\n+ load-following (OC-SVM)")
    box(ax, 0.45, 0.32, 0.24, 0.08, "Off-chain archive\nraw records held by\noperator + regulator")
    box(ax, 0.72, 0.32, 0.26, 0.08, "Batch builder\n10 s window →\nSHA-256 digest")
    # algorithm: DT / AI / ledger
    box(ax, 0.18, 0.705, 0.24, 0.09, "0D digital-twin model\n(Eqs. 1–3) → expected\nT and residual r_t", fc="#ffffff")
    box(ax, 0.18, 0.585, 0.24, 0.095, "Anomaly detection\nrule envelope OR\nOC-SVM (Alg. 1)", fc="#ffffff")
    box(ax, 0.18, 0.46, 0.24, 0.1, "Prognostics (Alg. 2)\nBSTS-T, BSTS-DT →\nP(T(t+H) ≥ T_trip)", fc="#ffffff")
    box(ax, 0.47, 0.46, 0.51, 0.335, "", fc=FILL["chain"], ec=ORANGE, lw=1.0)
    ax.text(0.725, 0.77, "Permissioned ledger (Besu, QBFT, 4 validators)",
            ha="center", fontsize=7.3, fontweight="bold", color=INK)
    sc = [("Telemetry\nNotary\n(batch digests)", 0.482, 0.62), ("Anomaly\nGuardian\n(risk events)", 0.606, 0.62),
          ("Compliance\nRegistry", 0.730, 0.62), ("Grid\nCoordinator\n(set-points)", 0.854, 0.62),
          ("Identity\nRegistry (roles)", 0.482, 0.48), ("Supplier / Part\nRegistries", 0.606, 0.48),
          ("Waste\nRegistry", 0.730, 0.48)]
    for t, x, y in sc:
        box(ax, x, y, 0.116, 0.115, t, fs=6.0)
    # application
    box(ax, 0.18, 0.855, 0.24, 0.09, "Operator dashboard\nadvisory only,\nno control actions", fc="#ffffff")
    box(ax, 0.45, 0.855, 0.24, 0.09, "Regulator / auditor\nrecomputes digest,\ncompares on-chain", fc="#ffffff")
    box(ax, 0.72, 0.855, 0.26, 0.09, "Lifecycle views\ncompliance, supply chain,\nwaste, grid set-points", fc="#ffffff")

    # flows
    arrow(ax, (0.30, 0.13), (0.30, 0.19))
    arrow(ax, (0.45, 0.0875), (0.42, 0.0875))
    arrow(ax, (0.42, 0.225), (0.45, 0.225))
    arrow(ax, (0.69, 0.225), (0.72, 0.225))
    arrow(ax, (0.85, 0.26), (0.85, 0.32))
    arrow(ax, (0.72, 0.36), (0.69, 0.36))
    path(ax, [(0.88, 0.40), (0.88, 0.46)], col=ORANGE)
    ax.text(0.885, 0.425, "digest tx", fontsize=6.0, color=INK2, va="center")
    path(ax, [(0.80, 0.26), (0.80, 0.285), (0.435, 0.285), (0.435, 0.51), (0.42, 0.51)], col=BLUE)
    arrow(ax, (0.30, 0.40), (0.30, 0.46))
    arrow(ax, (0.30, 0.68), (0.30, 0.705), style="<|-|>")
    arrow(ax, (0.30, 0.585), (0.30, 0.56), style="<|-|>")
    arrow(ax, (0.42, 0.635), (0.47, 0.635), col=ORANGE)
    arrow(ax, (0.42, 0.535), (0.47, 0.535), col=ORANGE)
    arrow(ax, (0.30, 0.795), (0.30, 0.855), col=BLUE)
    arrow(ax, (0.62, 0.795), (0.62, 0.855), col=ORANGE)
    arrow(ax, (0.85, 0.795), (0.85, 0.855), col=ORANGE)
    path(ax, [(0.50, 0.40), (0.50, 0.425), (0.452, 0.425), (0.452, 0.825), (0.52, 0.825), (0.52, 0.855)],
         col=MUTED, ls=(0, (3, 2)))
    # legend
    ax.plot([0.18, 0.21], [0.003, 0.003], color=BLUE, lw=1.2); ax.text(0.215, 0.003, "analytics data flow", va="center", fontsize=6.4, color=INK2)
    ax.plot([0.42, 0.45], [0.003, 0.003], color=ORANGE, lw=1.2); ax.text(0.455, 0.003, "ledger transactions", va="center", fontsize=6.4, color=INK2)
    ax.plot([0.68, 0.71], [0.003, 0.003], color=MUTED, lw=1.2, ls=(0, (3, 2))); ax.text(0.715, 0.003, "audit verification", va="center", fontsize=6.4, color=INK2)
    fig.savefig(FIG / "Fig1_architecture.png"); fig.savefig(FIG / "Fig1_architecture.pdf"); plt.close(fig)


def sequence():
    lanes = ["Plant I&C\n(OT, Level 2)", "Data diode\n+ gateway", "DT analytics\n(OC-SVM, BSTS)",
             "Operator\ndashboard", "Batch\nnotariser", "QBFT ledger\n(4 validators)", "Regulator /\nauditor"]
    xs = [0.075, 0.217, 0.358, 0.50, 0.642, 0.783, 0.925]
    fig, ax = plt.subplots(figsize=(7.2, 4.6))
    ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
    for x, l in zip(xs, lanes):
        box(ax, x - 0.062, 0.905, 0.124, 0.075, l, fs=6.1, fc="#f6f5f2")
        ax.plot([x, x], [0.04, 0.905], color=MUTED, lw=0.7, ls=(0, (2, 2)))

    def msg(y, i, j, text, col=INK2, ls="-", above=True):
        arrow(ax, (xs[i], y), (xs[j], y), col=col, ls=ls)
        ax.text((xs[i] + xs[j]) / 2, y + 0.012, text, ha="center", fontsize=6.4, color=INK)

    def note(y, i, text, h=0.05, w=0.16):
        box(ax, xs[i] - w / 2, y - h / 2, w, h, text, fs=6.2, fc="#ffffff", ec=MUTED)

    msg(0.855, 0, 1, "telemetry sample (1 Hz)")
    msg(0.79, 1, 2, "JSON record", col=BLUE)
    msg(0.79, 2, 4, "append to open batch", col=BLUE)
    note(0.715, 2, "DT step + residual;\nKalman update", w=0.15, h=0.055)
    note(0.715, 4, "every 10 s:\nSHA-256 digest", w=0.13, h=0.055)
    msg(0.635, 4, 5, "recordBatch(...)", col=ORANGE)
    note(0.565, 5, "QBFT commit\n(2 s blocks)", w=0.13, h=0.055)
    msg(0.495, 5, 4, "receipt (block, key)", col=ORANGE, ls=(0, (3, 2)))
    note(0.425, 2, "anomaly flag or\nP(breach) ≥ p*", w=0.13, h=0.055)
    msg(0.355, 2, 5, "risk event, linked to batch key", col=ORANGE)
    msg(0.29, 2, 3, "advisory alert", col=BLUE, ls=(0, (3, 2)))
    msg(0.225, 6, 5, "query key / events", col=ORANGE, ls=(0, (3, 2)))
    msg(0.165, 5, 6, "digest, time, signer", col=ORANGE)
    msg(0.105, 4, 6, "archived raw batch", col=MUTED, ls=(0, (3, 2)))
    note(0.045, 6, "recompute;\nmatch = intact", w=0.115, h=0.055)
    fig.savefig(FIG / "Fig3_dataflow_sequence.png"); fig.savefig(FIG / "Fig3_dataflow_sequence.pdf"); plt.close(fig)


if __name__ == "__main__":
    architecture()
    sequence()
    print("diagrams written")
