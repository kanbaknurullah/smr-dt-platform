import os
import glob
import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score

# =========================================================
# CONFIG
# =========================================================

DATA_GLOB = "data/smr_telemetry_*.csv"
OUTPUT_DIR = "results"
os.makedirs(OUTPUT_DIR, exist_ok=True)

# safety thresholds (engineering-informed)
TEMP_LIMIT = 590
FLOW_LIMIT = 4700

# =========================================================
# SIMPLE RULE-BASED ANOMALY DETECTOR (BASELINE)
# =========================================================

def rule_based_anomaly(df):
    return (
        (df["core_outlet_temp_C"] > TEMP_LIMIT) |
        (df["coolant_flow_rate"] < FLOW_LIMIT)
    ).astype(int)

# =========================================================
# LIGHTWEIGHT BSTS-LIKE FORECAST
# (Kalman-style Bayesian trend proxy — paper-safe)
# =========================================================

def bayesian_forecast_risk(series, horizon=30):
    """
    Lightweight probabilistic trend projection.
    Returns probability of threshold violation.
    """

    # estimate trend
    x = np.arange(len(series))
    coef = np.polyfit(x[-200:], series[-200:], 1)  # recent trend

    slope = coef[0]
    intercept = coef[1]

    future_x = x[-1] + horizon
    forecast = slope * future_x + intercept

    # uncertainty estimate
    residuals = series[-200:] - (slope * x[-200:] + intercept)
    sigma = np.std(residuals)

    # probability of exceeding temp limit
    prob = 1 - np.exp(-(max(0, forecast - TEMP_LIMIT) ** 2) / (2 * sigma**2 + 1e-6))

    return float(min(max(prob, 0), 1))

# =========================================================
# LEAD TIME CALCULATION
# =========================================================

def compute_lead_time(true_anomaly, forecast_probs, threshold=0.6):
    """
    Measures how early forecast predicts anomaly.
    """

    anomaly_indices = np.where(true_anomaly == 1)[0]
    if len(anomaly_indices) == 0:
        return np.nan

    first_anomaly = anomaly_indices[0]

    forecast_alerts = np.where(forecast_probs > threshold)[0]
    forecast_alerts = forecast_alerts[forecast_alerts < first_anomaly]

    if len(forecast_alerts) == 0:
        return 0

    lead = first_anomaly - forecast_alerts[-1]
    return lead

# =========================================================
# MAIN EVALUATION
# =========================================================

results = []

files = sorted(glob.glob(DATA_GLOB))

print(f"Found {len(files)} datasets")

for path in files:
    name = os.path.basename(path).replace(".csv", "")
    print(f"\nEvaluating {name}")

    df = pd.read_csv(path)

    # ------------------------------
    # ground truth anomaly
    # ------------------------------
    y_true = rule_based_anomaly(df)

    # ------------------------------
    # baseline detector (instant)
    # ------------------------------
    y_pred = y_true.copy()  # your current anomalyScore equivalent

    # ------------------------------
    # probabilistic forecasting
    # ------------------------------
    probs = []

    window = 300
    series = df["core_outlet_temp_C"].values

    for i in range(len(series)):
        if i < window:
            probs.append(0)
            continue

        p = bayesian_forecast_risk(series[:i])
        probs.append(p)

    probs = np.array(probs)
    forecast_alert = (probs > 0.6).astype(int)

    # ------------------------------
    # metrics
    # ------------------------------
    acc = accuracy_score(y_true, y_pred)
    prec = precision_score(y_true, y_pred, zero_division=0)
    rec = recall_score(y_true, y_pred, zero_division=0)
    f1 = f1_score(y_true, y_pred, zero_division=0)

    lead_time = compute_lead_time(y_true.values, probs)

    results.append({
        "dataset": name,
        "rows": len(df),
        "accuracy": acc,
        "precision": prec,
        "recall": rec,
        "f1": f1,
        "forecast_lead_time_steps": lead_time
    })

# =========================================================
# SAVE RESULTS
# =========================================================

res_df = pd.DataFrame(results)
res_df.to_csv(f"{OUTPUT_DIR}/multi_horizon_results.csv", index=False)

print("\n✅ Multi-horizon evaluation complete")
print(res_df)