"""
Early-warning detectors, vectorised over Monte Carlo runs.

Every detector returns a decision statistic s[r, k] (higher = more alarming). An alarm is raised
at the first k >= WARMUP_S with s[r, k] >= threshold. Thresholds are calibrated on validation
runs (see run_prognostics.py), never on the test runs.

Forecasting detectors return the probability that the outlet temperature exceeds the trip
set-point at t + H (manuscript Eq. 10), plus the forecast mean/std for calibration analysis.
"""
from __future__ import annotations

import numpy as np
from scipy.stats import norm

from smr_model import PLANT, WARMUP_S


# ---------------------------------------------------------------------------
# Conventional detectors
# ---------------------------------------------------------------------------

def stat_level(y):
    """Fixed-threshold alarm on the measured value (RPS trip / pre-trip alarm)."""
    return y


def _baseline(y, n0=WARMUP_S):
    mu = y[:, :n0].mean(axis=1, keepdims=True)
    sd = y[:, :n0].std(axis=1, keepdims=True) + 1e-9
    return mu, sd


def stat_ewma(y, lam=0.02):
    """Upward deviation of an EWMA of y from the run's own warm-up mean, in warm-up std units."""
    mu, sd = _baseline(y)
    z = np.empty_like(y)
    z[:, 0] = y[:, 0]
    for k in range(1, y.shape[1]):
        z[:, k] = lam * y[:, k] + (1 - lam) * z[:, k - 1]
    return (z - mu) / sd


def stat_cusum(y, k_ref=0.5):
    """One-sided (upward) tabular CUSUM on standardised y (Page, 1954)."""
    mu, sd = _baseline(y)
    x = (y - mu) / sd
    s = np.zeros_like(y)
    for k in range(1, y.shape[1]):
        s[:, k] = np.maximum(0.0, s[:, k - 1] + x[:, k] - k_ref)
    return s


# ---------------------------------------------------------------------------
# Forecast-based detectors
# ---------------------------------------------------------------------------

def _exceed_prob(mean, sd, limit, upper=True):
    if upper:
        return norm.sf(limit, loc=mean, scale=sd)
    return norm.cdf(limit, loc=mean, scale=sd)


def forecast_ols(y, H, W=300):
    """Rolling ordinary-least-squares linear trend over the last W samples, extrapolated H steps,
    with the classical prediction interval."""
    n_runs, n = y.shape
    mean = np.full((n_runs, n), np.nan)
    sd = np.full((n_runs, n), np.nan)
    x = np.arange(W, dtype=float)
    xb = x.mean()
    sxx = ((x - xb) ** 2).sum()
    # rolling sums via cumulative sums
    cs_y = np.cumsum(np.pad(y, ((0, 0), (1, 0))), axis=1)
    k_idx = np.arange(n)
    cs_ky = np.cumsum(np.pad(y * k_idx[None, :], ((0, 0), (1, 0))), axis=1)
    cs_y2 = np.cumsum(np.pad(y ** 2, ((0, 0), (1, 0))), axis=1)
    for k in range(W - 1, n):
        a, b = k - W + 1, k + 1
        sy = cs_y[:, b] - cs_y[:, a]
        sky = cs_ky[:, b] - cs_ky[:, a] - a * sy          # sum of local-index * y
        sy2 = cs_y2[:, b] - cs_y2[:, a]
        ybar = sy / W
        sxy = sky - W * xb * ybar
        slope = sxy / sxx
        icpt = ybar - slope * xb
        sse = np.maximum(sy2 - W * ybar ** 2 - slope * sxy, 1e-12)
        s2 = sse / (W - 2)
        x_new = (W - 1) + H
        mean[:, k] = icpt + slope * x_new
        sd[:, k] = np.sqrt(s2 * (1 + 1 / W + (x_new - xb) ** 2 / sxx))
    return mean, sd


def fit_arima111(y_nominal: np.ndarray):
    """Fit ARIMA(1,1,1) to nominal measured temperature (statsmodels, MLE)."""
    from statsmodels.tsa.arima.model import ARIMA
    res = ARIMA(y_nominal, order=(1, 1, 1), trend="n").fit()
    if not res.mle_retvals.get("converged", False):
        raise RuntimeError("ARIMA(1,1,1) ML fit did not converge")
    phi = float(res.params[res.param_names.index("ar.L1")])
    theta = float(res.params[res.param_names.index("ma.L1")])
    sigma2 = float(res.params[res.param_names.index("sigma2")])
    return dict(phi=phi, theta=theta, sigma=float(np.sqrt(sigma2)), loglik=float(res.llf), converged=True)


def forecast_arima111(y, H, phi, theta, sigma, **_):
    n_runs, n = y.shape
    d = np.diff(y, axis=1, prepend=y[:, :1])
    e = np.zeros_like(y)
    for k in range(1, n):
        e[:, k] = d[:, k] - phi * d[:, k - 1] - theta * e[:, k - 1]
    d1 = phi * d + theta * e                     # one-step-ahead forecast of the difference
    gain = (1 - phi ** H) / (1 - phi) if abs(1 - phi) > 1e-9 else H
    mean = y + d1 * gain
    psi = np.r_[1.0, (phi + theta) * phi ** np.arange(H - 1)]
    Psi = np.cumsum(psi)
    var = sigma ** 2 * np.sum(Psi ** 2)
    return mean, np.full_like(y, np.sqrt(var))


class LocalLinearTrend:
    """Gaussian local-linear-trend structural time-series model (manuscript Eqs. 6-9).
    With known variances the Kalman filter returns the exact Bayesian posterior of the latent
    level and slope; the H-step predictive distribution is Gaussian."""

    def __init__(self, sigma_obs, sigma_level, sigma_trend):
        self.H_ = sigma_obs ** 2
        self.Q = np.diag([sigma_level ** 2, sigma_trend ** 2])
        self.T = np.array([[1.0, 1.0], [0.0, 1.0]])

    def filter(self, y):
        """Vectorised Kalman filter. Returns filtered level, slope and covariance entries."""
        n_runs, n = y.shape
        a = np.stack([y[:, 0], np.zeros(n_runs)], axis=1)      # (r, 2)
        P = np.broadcast_to(np.diag([1.0, 1e-2]), (n_runs, 2, 2)).copy()
        lev = np.empty((n_runs, n)); slo = np.empty((n_runs, n))
        P11 = np.empty((n_runs, n)); P12 = np.empty((n_runs, n)); P22 = np.empty((n_runs, n))
        T, Q, H = self.T, self.Q, self.H_
        for k in range(n):
            a = a @ T.T
            P = T @ P @ T.T + Q
            S = P[:, 0, 0] + H
            K = P[:, :, 0] / S[:, None]
            v = y[:, k] - a[:, 0]
            a = a + K * v[:, None]
            P = P - K[:, :, None] * P[:, 0, :][:, None, :]
            lev[:, k], slo[:, k] = a[:, 0], a[:, 1]
            P11[:, k], P12[:, k], P22[:, k] = P[:, 0, 0], P[:, 0, 1], P[:, 1, 1]
        return lev, slo, P11, P12, P22

    def predictive(self, filt, H):
        lev, slo, P11, P12, P22 = filt
        # contribution of future state noise after H steps (computed by the same recursion)
        Pn = np.zeros((2, 2))
        for _ in range(H):
            Pn = self.T @ Pn @ self.T.T + self.Q
        mean = lev + H * slo
        var = P11 + 2 * H * P12 + H ** 2 * P22 + Pn[0, 0] + self.H_
        return mean, np.sqrt(var)


def fit_llt_mle(y_nominal: np.ndarray):
    """Maximum-likelihood (empirical-Bayes) estimate of the observation and level variances on nominal
    data. Under nominal operation the ML slope variance lies on its zero boundary, where the unconstrained
    local-linear-trend optimisation fails to converge (and stops at a lower likelihood). The variances are
    therefore estimated with the local-level special case (slope variance = 0); the slope variance used for
    forecasting is selected on validation runs (run_prognostics.py)."""
    from statsmodels.tsa.statespace.structural import UnobservedComponents
    res = UnobservedComponents(y_nominal, level="llevel").fit(disp=False)
    if not res.mle_retvals.get("converged", False):
        raise RuntimeError("local-level ML fit did not converge")
    p = dict(zip(res.model.param_names, res.params))
    return dict(sigma_obs=float(np.sqrt(p["sigma2.irregular"])),
                sigma_level=float(np.sqrt(p["sigma2.level"])),
                sigma_trend=0.0, loglik=float(res.llf), converged=True)


def stat_llt_temperature(y, H, sig):
    m = LocalLinearTrend(sig["sigma_obs"], sig["sigma_level"], sig["sigma_trend"])
    mean, sd = m.predictive(m.filter(y), H)
    return _exceed_prob(mean, sd, PLANT.T_trip), mean, sd


def stat_llt_dt(m_meas, P_meas, H, sig_flow, lam_P=0.01):
    """Physics-mapped variant: forecast the *flow* with the LLT model and map it through the
    digital-twin steady-state energy balance, T_eq = T_in + P / (m cp). An alarm means
    P(m_{t+H} < m_crit) is high, where m_crit is the flow at which T_eq reaches the trip set-point."""
    mrel = m_meas / PLANT.m0
    m = LocalLinearTrend(sig_flow["sigma_obs"], sig_flow["sigma_level"], sig_flow["sigma_trend"])
    mean, sd = m.predictive(m.filter(mrel), H)
    # smoothed thermal-power estimate
    Ps = np.empty_like(P_meas)
    Ps[:, 0] = P_meas[:, 0]
    for k in range(1, P_meas.shape[1]):
        Ps[:, k] = lam_P * P_meas[:, k] + (1 - lam_P) * Ps[:, k - 1]
    m_crit = Ps / (PLANT.cp * (PLANT.T_trip - PLANT.T_in)) / PLANT.m0
    return _exceed_prob(mean, sd, m_crit, upper=False), mean, sd


# ---------------------------------------------------------------------------
# Alarm extraction
# ---------------------------------------------------------------------------

def first_alarm(stat, thr, t):
    s = stat[:, WARMUP_S:]
    hit = s >= thr
    idx = np.argmax(hit, axis=1)
    return np.where(hit.any(axis=1), t[WARMUP_S + idx], np.nan)


def max_stat(stat):
    return np.nanmax(stat[:, WARMUP_S:], axis=1)
