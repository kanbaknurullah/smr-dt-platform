import numpy as np
import pandas as pd
from scipy.stats import norm
from baseline_anomaly import rule_based_detector


# ============================================================
# Bayesian Structural Time Series (Local Linear Trend)
# ============================================================

class BSTSLocalLinearTrend:
    def __init__(
        self,
        sigma_obs=0.5,
        sigma_level=0.05,
        sigma_trend=0.01,
    ):
        """
        Local linear trend BSTS model.
        """

        # Observation matrix
        self.Z = np.array([[1.0, 0.0]])

        # State transition
        self.T = np.array([
            [1.0, 1.0],
            [0.0, 1.0]
        ])

        self.R = np.eye(2)

        self.H = sigma_obs ** 2
        self.Q = np.diag([
            sigma_level ** 2,
            sigma_trend ** 2
        ])

        # filtered state containers
        self.alpha_filt = None
        self.P_filt = None

    # --------------------------------------------------------
    # FAST ONLINE KALMAN FILTER (O(N))
    # --------------------------------------------------------
    def filter(self, y):
        y = np.asarray(y)
        n = len(y)

        alpha = np.zeros((n, 2))
        P = np.zeros((n, 2, 2))

        # diffuse prior
        a_prev = np.array([y[0], 0.0])
        P_prev = np.eye(2) * 10

        for t in range(n):
            # prediction
            a_pred = self.T @ a_prev
            P_pred = self.T @ P_prev @ self.T.T + self.Q

            # update
            y_pred = self.Z @ a_pred
            S = self.Z @ P_pred @ self.Z.T + self.H
            K = P_pred @ self.Z.T / S

            v = y[t] - y_pred
            a_upd = a_pred + (K.flatten() * v)
            P_upd = P_pred - K @ self.Z @ P_pred

            alpha[t] = a_upd
            P[t] = P_upd

            a_prev = a_upd
            P_prev = P_upd

        self.alpha_filt = alpha
        self.P_filt = P

    # --------------------------------------------------------
    # Forecast from arbitrary time index
    # --------------------------------------------------------
    def forecast_from(self, t, horizon=60):
        a = self.alpha_filt[t].copy()
        P = self.P_filt[t].copy()

        means = []
        vars_ = []

        for _ in range(horizon):
            a = self.T @ a
            P = self.T @ P @ self.T.T + self.Q

            y_mean = float(self.Z @ a)
            y_var = float(self.Z @ P @ self.Z.T + self.H)

            means.append(y_mean)
            vars_.append(y_var)

        return np.array(means), np.array(vars_)


# ============================================================
# Breach probability (Eq. 4)
# ============================================================

def breach_probability(mean, var, safety_limit):
    std = np.sqrt(var)
    return 1 - norm.cdf(safety_limit, loc=mean, scale=std)


# ============================================================
# Column resolver (robust to dataset variants)
# ============================================================

def resolve_signal_columns(df):
    colmap = {}

    # flow column
    if "primary_flow_kg_s" in df.columns:
        colmap["flow"] = "primary_flow_kg_s"
    elif "coolant_flow_rate" in df.columns:
        colmap["flow"] = "coolant_flow_rate"
    else:
        raise ValueError(f"No flow column found. Columns: {df.columns.tolist()}")

    # temperature column
    if "core_outlet_temp_C" in df.columns:
        colmap["temp"] = "core_outlet_temp_C"
    elif "core_outlet_temp" in df.columns:
        colmap["temp"] = "core_outlet_temp"
    elif "core_temp" in df.columns:
        colmap["temp"] = "core_temp"
    else:
        raise ValueError(f"No temperature column found. Columns: {df.columns.tolist()}")

    # pressure optional
    if "pressure" in df.columns:
        colmap["pressure"] = "pressure"

    return colmap


# ============================================================
# LOFA degradation injector
# ============================================================

def inject_pump_degradation(df, time_col, start_t=1200, severity=0.0008):
    df = df.copy()

    colmap = resolve_signal_columns(df)
    flow_col = colmap["flow"]

    degradation = np.maximum(0, df[time_col] - start_t) * severity
    df[flow_col] = df[flow_col] * (1 - degradation)

    return df


# ============================================================
# Main experiment runner (FAST)
# ============================================================

def run_bsts_experiment(csv_path):
    print(f"\n=== Running BSTS on: {csv_path} ===")

    df = pd.read_csv(csv_path)
    colmap = resolve_signal_columns(df)
    print("Detected columns:", colmap)

    # --------------------------------------------------
    # Time column handling
    # --------------------------------------------------
    if "time" in df.columns:
        time_col = "time"
    elif "timestamp" in df.columns:
        time_col = "timestamp"
    else:
        df["time"] = np.arange(len(df))
        time_col = "time"

    if not np.issubdtype(df[time_col].dtype, np.number):
        df["time"] = np.arange(len(df))
        time_col = "time"

    # --------------------------------------------------
    # Ground truth failure
    # --------------------------------------------------
    df["true_failure"] = (df[time_col] >= 1200).astype(int)

    # --------------------------------------------------
    # Inject degradation
    # --------------------------------------------------
    df = inject_pump_degradation(df, time_col, start_t=1200)

    # --------------------------------------------------
    # Extract signal
    # --------------------------------------------------
    temp_col = colmap["temp"]
    y = df[temp_col].values

    # ==================================================
    # FAST ONLINE FILTER (KEY SPEEDUP)
    # ==================================================
    model = BSTSLocalLinearTrend()
    model.filter(y)

    safety_limit = 320.0
    horizon = 60

    alerts = []
    true_events = []

    # ==================================================
    # FAST evaluation loop
    # ==================================================
    for t in range(100, len(y) - horizon):
        mean_f, var_f = model.forecast_from(t, horizon)

        prob = breach_probability(mean_f[-1], var_f[-1], safety_limit)
        alert = prob > 0.95
        alerts.append(alert)

        future_window = df["true_failure"].iloc[t:t+horizon]
        true_event = future_window.max() == 1
        true_events.append(true_event)

    # --------------------------------------------------
    # Lead time
    # --------------------------------------------------
    lead_times = [horizon for a, te in zip(alerts, true_events) if a and te]
    avg_lead_time = np.mean(lead_times) if lead_times else 0
    print("Avg Lead Time (steps):", avg_lead_time)

    # ==================================================
    # BSTS metrics
    # ==================================================
    from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score

    acc = accuracy_score(true_events, alerts)
    prec = precision_score(true_events, alerts, zero_division=0)
    rec = recall_score(true_events, alerts, zero_division=0)
    f1 = f1_score(true_events, alerts, zero_division=0)

    print("\n=== BSTS PERFORMANCE ===")
    print("Accuracy:", acc)
    print("Precision:", prec)
    print("Recall:", rec)
    print("F1:", f1)

    # ==================================================
    # Baseline comparison
    # ==================================================
    baseline_pred = rule_based_detector(df[temp_col].values)

    b_acc = accuracy_score(df["true_failure"], baseline_pred)
    b_prec = precision_score(df["true_failure"], baseline_pred, zero_division=0)
    b_rec = recall_score(df["true_failure"], baseline_pred, zero_division=0)
    b_f1 = f1_score(df["true_failure"], baseline_pred, zero_division=0)

    print("\n=== BASELINE PERFORMANCE ===")
    print("Accuracy:", b_acc)
    print("Precision:", b_prec)
    print("Recall:", b_rec)
    print("F1:", b_f1)

    return acc, prec, rec, f1


# ============================================================
# Entry point
# ============================================================

if __name__ == "__main__":
    run_bsts_experiment("data/smr_telemetry_long_5min_5years.csv")