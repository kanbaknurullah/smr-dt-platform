import pandas as pd
import matplotlib.pyplot as plt
from bsts_forecast import BSTSLocalLinearTrend
import numpy as np
import os

# =====================================================
# Matplotlib publication styling (Q1 quality)
# =====================================================
plt.rcParams.update({
    "font.size": 11,
    "axes.titlesize": 12,
    "axes.labelsize": 11,
    "legend.fontsize": 10,
    "figure.dpi": 120,
})

os.makedirs("results", exist_ok=True)

# =====================================================
# Load data
# =====================================================
df = pd.read_csv("data/smr_telemetry_long_5min_5years.csv")

# robust temperature column detection
if "core_outlet_temp_C" in df.columns:
    temp_col = "core_outlet_temp_C"
elif "core_outlet_temp" in df.columns:
    temp_col = "core_outlet_temp"
elif "core_temp" in df.columns:
    temp_col = "core_temp"
else:
    raise ValueError(f"No temperature column found. Columns: {df.columns.tolist()}")

y = df[temp_col].values
n = len(y)

# =====================================================
# FULL-SERIES FILTERING (correct BSTS usage)
# =====================================================
model = BSTSLocalLinearTrend()
model.filter(y)  # ✅ full-series online filtering

# =====================================================
# Forecast settings
# =====================================================
t_forecast = 1500
horizon = 300

mean_f, var_f = model.forecast_from(t_forecast, horizon=horizon)
std = np.sqrt(var_f)

# =====================================================
# Publication-quality figure
# =====================================================
plt.figure(figsize=(7.2, 4.2))  # journal-friendly aspect

# observed history
plt.plot(
    range(t_forecast),
    y[:t_forecast],
    linewidth=1.8,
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
    320,
    linestyle="--",
    linewidth=1.2,
    label="Safety limit"
)

# degradation onset
plt.axvline(
    1200,
    linestyle=":",
    linewidth=1.5,
    color="red",
    label="Degradation onset"
)

plt.xlabel("Time step")
plt.ylabel("Core outlet temperature (°C)")
plt.title("Probabilistic BSTS Forecast under LOFA Degradation")

plt.legend(frameon=True)
plt.grid(alpha=0.25)

plt.tight_layout()
plt.savefig(
    "results/figure3_bsts_forecast.png",
    dpi=600,  # ✅ journal quality
    bbox_inches="tight"
)
plt.show()

print("Saved: results/figure3_bsts_forecast.png")