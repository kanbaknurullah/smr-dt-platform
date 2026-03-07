import pandas as pd
import matplotlib.pyplot as plt
import numpy as np
import os

from bsts_forecast import BSTSLocalLinearTrend, breach_probability

# =====================================================
# Publication styling (journal ready)
# =====================================================
plt.rcParams.update({
    "font.size": 11,
    "axes.titlesize": 12,
    "axes.labelsize": 11,
    "legend.fontsize": 9,
    "figure.dpi": 120,
})

os.makedirs("results", exist_ok=True)

# =====================================================
# Load data
# =====================================================
df = pd.read_csv("data/smr_telemetry_medium_1min_1year.csv")

# robust temperature detection
if "core_outlet_temp_C" in df.columns:
    temp_col = "core_outlet_temp_C"
elif "core_outlet_temp" in df.columns:
    temp_col = "core_outlet_temp"
elif "core_temp" in df.columns:
    temp_col = "core_temp"
else:
    raise ValueError("Temperature column not found")

y = df[temp_col].values
n = len(y)

# =====================================================
# FULL BSTS filtering
# =====================================================
model = BSTSLocalLinearTrend()
model.filter(y)

# =====================================================
# Forecast configuration
# =====================================================
t_forecast = 1500
horizon = 300
safety_limit = 320.0
alert_threshold = 0.95

mean_f, var_f = model.forecast_from(t_forecast, horizon)
std = np.sqrt(var_f)

# =====================================================
# Compute breach probability trajectory
# =====================================================
probs = breach_probability(mean_f, var_f, safety_limit)

# first alert index
alert_indices = np.where(probs > alert_threshold)[0]
alert_step = alert_indices[0] if len(alert_indices) > 0 else None

# =====================================================
# -------- FIGURE 1: Main probabilistic forecast --------
# =====================================================
plt.figure(figsize=(7.2, 4.4))

# observed history
plt.plot(
    range(t_forecast),
    y[:t_forecast],
    linewidth=1.6,
    label="Observed temperature"
)

# forecast mean
plt.plot(
    range(t_forecast, t_forecast + horizon),
    mean_f,
    linewidth=2.0,
    linestyle="--",
    label="BSTS forecast"
)

# credible interval
plt.fill_between(
    range(t_forecast, t_forecast + horizon),
    mean_f - 1.96 * std,
    mean_f + 1.96 * std,
    alpha=0.25,
    label="95% credible interval"
)

# safety limit
plt.axhline(
    safety_limit,
    linestyle="--",
    linewidth=1.2,
    label="Safety limit"
)

# degradation onset
plt.axvline(
    1200,
    linestyle=":",
    linewidth=1.4,
    color="red",
    label="Degradation onset"
)

# =====================================================
# EARLY WARNING SHADING
# =====================================================
if alert_step is not None:
    alert_time = t_forecast + alert_step

    plt.axvspan(
        alert_time,
        t_forecast + horizon,
        alpha=0.12,
        label="Early warning region"
    )

    # lead time annotation
    lead_time = 1200 - alert_time

    plt.annotate(
        f"Lead time ≈ {abs(lead_time)} steps",
        xy=(alert_time, safety_limit),
        xytext=(alert_time + horizon * 0.15, safety_limit + 2),
        arrowprops=dict(arrowstyle="->", lw=1.2),
    )

plt.xlabel("Time step")
plt.ylabel("Core outlet temperature (°C)")
plt.title("BSTS Early Warning of LOFA Degradation")

plt.legend(frameon=True)
plt.grid(alpha=0.25)
plt.tight_layout()

plt.savefig(
    "results/figure3_bsts_early_warning.png",
    dpi=600,
    bbox_inches="tight"
)
plt.show()

print("Saved: results/figure3_bsts_early_warning.png")

# =====================================================
# -------- FIGURE 2: Multi-horizon comparison --------
# =====================================================
horizons = [30, 60, 120, 300]

plt.figure(figsize=(7.2, 4.4))

for h in horizons:
    mf, vf = model.forecast_from(t_forecast, horizon=h)
    plt.plot(
        range(t_forecast, t_forecast + h),
        mf,
        linewidth=1.8,
        label=f"Horizon = {h}"
    )

plt.axhline(
    safety_limit,
    linestyle="--",
    linewidth=1.2,
    label="Safety limit"
)

plt.axvline(
    1200,
    linestyle=":",
    linewidth=1.4,
    color="red",
    label="Degradation onset"
)

plt.xlabel("Time step")
plt.ylabel("Forecast temperature (°C)")
plt.title("Multi-Horizon BSTS Forecast Comparison")

plt.legend(ncol=2, frameon=True)
plt.grid(alpha=0.25)
plt.tight_layout()

plt.savefig(
    "results/figure4_multi_horizon.png",
    dpi=600,
    bbox_inches="tight"
)
plt.show()

print("Saved: results/figure4_multi_horizon.png")