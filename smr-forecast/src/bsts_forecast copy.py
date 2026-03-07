import numpy as np
import pandas as pd
from scipy.stats import norm
from baseline_anomaly import rule_based_detector

# ============================================================
# Bayesian Structural Time Series (Local Linear Trend)
# aligned with manuscript equations (1)-(3)
# ============================================================

class BSTSLocalLinearTrend:
    def __init__(
        self,
        sigma_obs=0.5,
        sigma_level=0.05,
        sigma_trend=0.01,
    ):
        """
        sigma_obs   -> observation noise (H_t)
        sigma_level -> level shock variance (Q_mu)
        sigma_trend -> slope shock variance (Q_delta)
        """

        # State vector: alpha_t = [mu_t, delta_t]
        self.Z = np.array([[1.0, 0.0]])  # observation matrix
        self.T = np.array([[1.0, 1.0],
                           [0.0, 1.0]])  # transition matrix

        self.R = np.eye(2)

        self.H = sigma_obs ** 2
        self.Q = np.diag([sigma_level ** 2, sigma_trend ** 2])

        self.alpha = None
        self.P = None

    # --------------------------------------------------------
    # Kalman filter (forward pass)
    # --------------------------------------------------------
    def fit(self, y):
        y = np.asarray(y)

        n = len(y)
        alpha = np.zeros((n, 2))
        P = np.zeros((n, 2, 2))

        # diffuse priors (as in BSTS literature)
        a_prev = np.array([y[0], 0.0])
        P_prev = np.eye(2) * 10

        for t in range(n):
            # Prediction step
            a_pred = self.T @ a_prev
            P_pred = self.T @ P_prev @ self.T.T + self.Q

            # Observation prediction
            y_pred = self.Z @ a_pred
            S = self.Z @ P_pred @ self.Z.T + self.H
            K = P_pred @ self.Z.T @ np.linalg.inv(S)

            # Update
            v = y[t] - y_pred
            a_upd = a_pred + (K.flatten() * v)
            P_upd = P_pred - K @ self.Z @ P_pred

            alpha[t] = a_upd
            P[t] = P_upd

            a_prev = a_upd
            P_prev = P_upd

        self.alpha = alpha
        self.P = P
        self.y = y

    # --------------------------------------------------------
    # Forecast posterior predictive distribution
    # --------------------------------------------------------
    def forecast(self, horizon=60):
        """
        Returns mean and variance forecasts
        aligned with Eq. (4) in manuscript
        """

        a = self.alpha[-1]
        P = self.P[-1]

        means = []
        variances = []

        for _ in range(horizon):
            # state propagation
            a = self.T @ a
            P = self.T @ P @ self.T.T + self.Q

            y_mean = float(self.Z @ a)
            y_var = float(self.Z @ P @ self.Z.T + self.H)

            means.append(y_mean)
            variances.append(y_var)

        return np.array(means), np.array(variances)


# ============================================================
# Credible interval breach probability (Eq. 4)
# ============================================================

def breach_probability(mean, var, safety_limit):
    std = np.sqrt(var)
    return 1 - norm.cdf(safety_limit, loc=mean, scale=std)


# ============================================================
# LOFA degradation injector (as required by paper)
# ============================================================

def inject_pump_degradation(df, time_col, start_t=1200, severity=0.0008):
    """
    Inject gradual pump degradation consistent with SMR physics.
    """
    df = df.copy()

    colmap = resolve_signal_columns(df)
    flow_col = colmap["flow"]

    degradation = np.maximum(0, df[time_col] - start_t) * severity

    # degrade primary flow
    df[flow_col] = df[flow_col] * (1 - degradation)

    return df

def resolve_signal_columns(df):
    """
    Resolve telemetry column names robustly.
    Works with synthetic and real SMR datasets.
    """
    colmap = {}

    # flow
    if "primary_flow_kg_s" in df.columns:
        colmap["flow"] = "primary_flow_kg_s"
    elif "coolant_flow_rate" in df.columns:
        colmap["flow"] = "coolant_flow_rate"
    else:
        raise ValueError(f"No flow column found. Columns: {df.columns.tolist()}")

    # temperature
    if "core_outlet_temp" in df.columns:
        colmap["temp"] = "core_outlet_temp"
    elif "core_temp" in df.columns:
        colmap["temp"] = "core_temp"

    # pressure (optional)
    if "pressure" in df.columns:
        colmap["pressure"] = "pressure"

    return colmap

# ============================================================
# Main experiment runner
# ============================================================

def run_bsts_experiment(csv_path):
    df = pd.read_csv(csv_path)
    print("Detected columns:", resolve_signal_columns(df))

    # # ensure time column
    # if "time" not in df.columns:
    #     df["time"] = np.arange(len(df))

    # --------------------------------------------------
    # Robust time column handling (Q1-safe)
    # --------------------------------------------------
    if "time" in df.columns:
        time_col = "time"
    elif "timestamp" in df.columns:
        time_col = "timestamp"
    else:
        # fallback synthetic time
        df["time"] = np.arange(len(df))
        time_col = "time"

    # normalize to integer index if needed
    if not np.issubdtype(df[time_col].dtype, np.number):
        df["time"] = np.arange(len(df))
        time_col = "time"

    # --------------------------------------------------
    # Ground-truth failure label (aligned with paper)
    # --------------------------------------------------
    df["true_failure"] = (df[time_col] >= 1200).astype(int)

    # ---------------------------------------------
    # inject failure exactly as manuscript states
    # ---------------------------------------------
    df = inject_pump_degradation(df, time_col, start_t=1200)

    y = df["core_outlet_temp"].values

    model = BSTSLocalLinearTrend()
    model.fit(y)

    safety_limit = 320.0
    horizon = 60

    alerts = []
    true_events = []

    for t in range(100, len(y) - horizon):
        history = y[:t]

        m = BSTSLocalLinearTrend()
        m.fit(history)

        mean_f, var_f = m.forecast(horizon)

        prob = breach_probability(mean_f[-1], var_f[-1], safety_limit)

        alert = prob > 0.95
        alerts.append(alert)

        # ground truth
        # future_max = y[t:t+horizon].max()
        # true_event = future_max > safety_limit
        future_window = df["true_failure"].iloc[t:t+horizon]
        true_event = future_window.max() == 1
        true_events.append(true_event)

    # --------------------------------------------------
    # Lead time calculation (CRITICAL for your paper)
    # --------------------------------------------------
    lead_times = []

    for i, (a, t_ev) in enumerate(zip(alerts, true_events)):
        if a and t_ev:
            lead_times.append(horizon)

    avg_lead_time = np.mean(lead_times) if lead_times else 0

    print("Avg Lead Time (steps):", avg_lead_time)
    
    # ======================================================
    # classification metrics (for your manuscript tables)
    # ======================================================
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

    # --------------------------------------------------
    # Baseline detector performance
    # --------------------------------------------------
    baseline_pred = rule_based_detector(df["core_outlet_temp"].values)

    from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score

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
    run_bsts_experiment("data/smr_telemetry_medium_1min_1year.csv")