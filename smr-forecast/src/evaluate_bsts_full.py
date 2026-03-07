import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import os

from scipy.stats import ttest_rel
from sklearn.metrics import f1_score

from bsts_forecast import BSTSLocalLinearTrend, breach_probability
from baseline_anomaly import rule_based_detector

os.makedirs("results", exist_ok=True)

# ======================================================
# Load data
# ======================================================
df = pd.read_csv("data/smr_telemetry_short_1hz_2hours.csv")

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

# synthetic ground truth (consistent with your pipeline)
time_index = np.arange(n)
true_failure = (time_index >= 1200).astype(int)

# ======================================================
# FULL BSTS filtering
# ======================================================
model = BSTSLocalLinearTrend()
model.filter(y)

# ======================================================
# Evaluation settings
# ======================================================
t_forecast = 1500
safety_limit = 320.0
alert_threshold = 0.95
horizons = [30, 60, 120, 300]

results = []

# ======================================================
# MULTI-HORIZON EVALUATION
# ======================================================
for h in horizons:

    mean_f, var_f = model.forecast_from(t_forecast, horizon=h)
    probs = breach_probability(mean_f, var_f, safety_limit)

    alert = (probs[-1] > alert_threshold)

    # lead time
    breach_indices = np.where(probs > alert_threshold)[0]
    if len(breach_indices) > 0:
        alert_time = t_forecast + breach_indices[0]
        lead_time = 1200 - alert_time
    else:
        lead_time = np.nan

    results.append({
        "horizon": h,
        "breach_probability": float(probs[-1]),
        "alert_triggered": int(alert),
        "lead_time_steps": lead_time
    })

results_df = pd.DataFrame(results)
results_df.to_csv("results/multi_horizon_results.csv", index=False)

print("\nSaved: results/multi_horizon_results.csv")
print(results_df)

# ======================================================
# BASELINE VS BSTS SIGNIFICANCE TEST
# ======================================================
window = 60
bsts_preds = []
baseline_preds = []
true_events = []

for t in range(200, n - window):

    mf, vf = model.forecast_from(t, horizon=window)
    prob = breach_probability(mf[-1], vf[-1], safety_limit)
    bsts_alert = prob > alert_threshold

    baseline_alert = rule_based_detector(y)[t]

    future_window = true_failure[t:t+window]
    true_event = future_window.max() == 1

    bsts_preds.append(bsts_alert)
    baseline_preds.append(baseline_alert)
    true_events.append(true_event)

bsts_f1 = f1_score(true_events, bsts_preds)
baseline_f1 = f1_score(true_events, baseline_preds)

# paired significance test
diff_bsts = np.array(bsts_preds, dtype=int)
diff_base = np.array(baseline_preds, dtype=int)

stat, p_value = ttest_rel(diff_bsts, diff_base)

print("\n=== SIGNIFICANCE TEST ===")
print("BSTS F1:", bsts_f1)
print("Baseline F1:", baseline_f1)
print("p-value:", p_value)

# save summary
summary_df = pd.DataFrame([{
    "bsts_f1": bsts_f1,
    "baseline_f1": baseline_f1,
    "p_value": p_value
}])
summary_df.to_csv("results/statistical_test.csv", index=False)

# ======================================================
# ABLATION STUDY (noise sensitivity)
# ======================================================
noise_levels = [0.1, 0.3, 0.5, 1.0]
f1_scores = []

for noise in noise_levels:

    noisy_y = y + np.random.normal(0, noise, size=len(y))

    model_noise = BSTSLocalLinearTrend()
    model_noise.filter(noisy_y)

    preds = []
    truths = []

    for t in range(200, n - window):

        mf, vf = model_noise.forecast_from(t, horizon=window)
        prob = breach_probability(mf[-1], vf[-1], safety_limit)
        alert = prob > alert_threshold

        future_window = true_failure[t:t+window]
        true_event = future_window.max() == 1

        preds.append(alert)
        truths.append(true_event)

    f1_scores.append(f1_score(truths, preds))

# ======================================================
# ABLATION FIGURE (publication quality)
# ======================================================
plt.figure(figsize=(6.5, 4.2))
plt.plot(noise_levels, f1_scores, marker="o", linewidth=2)

plt.xlabel("Observation noise σ")
plt.ylabel("F1-score")
plt.title("BSTS Robustness to Measurement Noise")
plt.grid(alpha=0.3)
plt.tight_layout()

plt.savefig(
    "results/figure5_ablation_noise.png",
    dpi=600,
    bbox_inches="tight"
)
plt.show()

print("Saved: results/figure5_ablation_noise.png")

# ======================================================
# LATEX TABLE GENERATOR
# ======================================================
latex_table = results_df.to_latex(
    index=False,
    float_format="%.4f",
    caption="Multi-horizon BSTS early warning performance.",
    label="tab:bsts_multi_horizon"
)

with open("results/table_multi_horizon.tex", "w") as f:
    f.write(latex_table)

print("Saved: results/table_multi_horizon.tex")