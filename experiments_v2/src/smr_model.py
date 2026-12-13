"""
Zero-dimensional (lumped-parameter) SMR primary-system model and scenario generator.

Energy balance (manuscript Eq. 1-3):
    C dT/dt = P(t) - m(t) * cp * (T - T_in)
    P(t)    = P_ref(t) * P0 * (1 + alpha_T * (T - T0))

All scenarios are simulated in batches (rows = Monte Carlo runs, columns = 1 s steps),
so that every random draw is reproducible from a single integer seed.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

# ---------------------------------------------------------------------------
# Plant parameters (manuscript Table 2)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class PlantParams:
    P0: float = 160e6          # nominal thermal power [W]
    C: float = 3.5e8           # lumped thermal inertia of primary system [J/K]
    cp: float = 5.2e3          # coolant specific heat at PWR conditions [J/(kg K)]
    m0: float = 770.0          # nominal primary mass flow [kg/s]
    T_in: float = 265.0        # core inlet temperature [degC] (held by secondary side)
    alpha_T: float = -3.5e-4   # lumped temperature feedback on power [1/K]
    T_trip: float = 320.0      # high core-outlet-temperature trip set-point [degC]

    @property
    def T0(self) -> float:
        """Nominal steady-state core outlet temperature [degC]."""
        return self.T_in + self.P0 / (self.m0 * self.cp)

    @property
    def tau(self) -> float:
        """Thermal time constant C / (m0 cp) [s]."""
        return self.C / (self.m0 * self.cp)


PLANT = PlantParams()


@dataclass(frozen=True)
class NoiseParams:
    sigma_T: float = 0.30      # RTD noise on outlet temperature [degC]
    sigma_m_rel: float = 0.010  # flow-meter noise, relative
    sigma_P_rel: float = 0.005  # thermal-power estimate noise, relative
    proc_m_rel: float = 0.003  # slow process fluctuation of flow (AR(1)), relative
    proc_P_rel: float = 0.002  # slow process fluctuation of power (AR(1)), relative
    ar_coef: float = 0.995     # AR(1) coefficient of process fluctuations (1 s step)


NOISE = NoiseParams()

DURATION_S = 7200   # 2 h per run, 1 Hz sampling
WARMUP_S = 600      # detectors are not evaluated during filter warm-up

SCENARIOS = {
    # name: (label, physically breaches trip?, anomalous?)
    "S1_LOFA_slow": ("Gradual pump degradation (30-60 min ramp)", True, True),
    "S2_LOFA_fast": ("Pump coast-down (5-10 min ramp)", True, True),
    "S3_LOFA_step": ("Abrupt partial loss of flow (pump trip)", True, True),
    "S4_subthreshold": ("Sub-threshold pump degradation (no trip)", False, True),
    "S5_load_follow": ("Load-following manoeuvre 100-80-100 %", False, False),
    "S6_nominal": ("Nominal steady state", False, False),
    "S7_sensor_drift": ("Outlet-temperature sensor drift", False, True),
}


@dataclass
class Batch:
    scenario: str
    t: np.ndarray                 # (n_steps,)
    T_true: np.ndarray            # (n_runs, n_steps)
    T_meas: np.ndarray
    m_meas: np.ndarray
    P_meas: np.ndarray
    m_true: np.ndarray
    P_true: np.ndarray
    t_fault: np.ndarray           # (n_runs,) fault/manoeuvre onset [s] (nan if none)
    t_breach: np.ndarray          # (n_runs,) first physical crossing of T_trip [s] (nan if none)
    meta: dict = field(default_factory=dict)


def _ar1(rng, n_runs, n_steps, sigma, phi):
    """Stationary AR(1) process with marginal std = sigma."""
    e = rng.normal(0.0, sigma * np.sqrt(1 - phi ** 2), size=(n_runs, n_steps))
    x = np.empty_like(e)
    x[:, 0] = rng.normal(0.0, sigma, size=n_runs)
    for k in range(1, n_steps):
        x[:, k] = phi * x[:, k - 1] + e[:, k]
    return x


def _ramp(t, t0, dur):
    """0 before t0, linear 0->1 over dur, 1 afterwards. t: (n_steps,), t0/dur: (n_runs,)."""
    if np.isscalar(dur):
        dur = np.full_like(t0, float(dur))
    r = (t[None, :] - t0[:, None]) / np.maximum(dur[:, None], 1e-9)
    return np.clip(r, 0.0, 1.0)


def simulate(scenario: str, n_runs: int, seed: int,
             plant: PlantParams = PLANT, noise: NoiseParams = NOISE,
             duration: int = DURATION_S,
             lf_depth=(0.15, 0.25), lf_ramp=(600, 1200), lf_hold=(600, 1200)) -> Batch:
    """lf_* set the load-following envelope (S5). The defaults reproduce the reported scenario;
    wider ranges are used only to augment the OC-SVM training set in the sensitivity analysis."""
    rng = np.random.default_rng(seed)
    t = np.arange(duration, dtype=float)
    n = len(t)

    flow_frac = np.ones((n_runs, n))   # m(t)/m0 (deterministic part)
    power_ref = np.ones((n_runs, n))   # P_ref(t)
    drift = np.zeros((n_runs, n))      # additive sensor bias on T_meas
    t_fault = np.full(n_runs, np.nan)
    meta = {}

    onset = rng.uniform(1800, 3000, size=n_runs)

    if scenario == "S1_LOFA_slow":
        f_end = rng.uniform(0.58, 0.68, n_runs)
        dur = rng.uniform(1800, 3600, n_runs)
        flow_frac = 1 - (1 - f_end)[:, None] * _ramp(t, onset, dur)
        t_fault = onset
        meta.update(f_end=f_end, ramp_s=dur)
    elif scenario == "S2_LOFA_fast":
        f_end = rng.uniform(0.58, 0.68, n_runs)
        dur = rng.uniform(300, 600, n_runs)
        flow_frac = 1 - (1 - f_end)[:, None] * _ramp(t, onset, dur)
        t_fault = onset
        meta.update(f_end=f_end, ramp_s=dur)
    elif scenario == "S3_LOFA_step":
        f_end = rng.uniform(0.58, 0.68, n_runs)
        flow_frac = 1 - (1 - f_end)[:, None] * (t[None, :] >= onset[:, None])
        t_fault = onset
        meta.update(f_end=f_end)
    elif scenario == "S4_subthreshold":
        f_end = rng.uniform(0.80, 0.90, n_runs)
        dur = rng.uniform(1800, 3600, n_runs)
        flow_frac = 1 - (1 - f_end)[:, None] * _ramp(t, onset, dur)
        t_fault = onset
        meta.update(f_end=f_end, ramp_s=dur)
    elif scenario == "S5_load_follow":
        depth = rng.uniform(*lf_depth, n_runs)         # default 100 % -> 75-85 %
        ramp = rng.uniform(*lf_ramp, n_runs)           # default 1-2 %/min class ramps
        hold = rng.uniform(*lf_hold, n_runs)
        down = _ramp(t, onset, ramp)
        up = _ramp(t, onset + ramp + hold, ramp)
        power_ref = 1 - depth[:, None] * (down - up)
        t_fault = onset
        meta.update(depth=depth, ramp_s=ramp, hold_s=hold)
    elif scenario == "S6_nominal":
        pass
    elif scenario == "S7_sensor_drift":
        rate = rng.uniform(15, 25, n_runs) / 3600.0    # +15...25 degC per hour
        drift = rate[:, None] * np.maximum(0.0, t[None, :] - onset[:, None])
        t_fault = onset
        meta.update(drift_rate_C_per_h=rate * 3600)
    else:
        raise ValueError(scenario)

    # process fluctuations (true plant), then integrate the energy balance
    m_true = plant.m0 * flow_frac * (1 + _ar1(rng, n_runs, n, noise.proc_m_rel, noise.ar_coef))
    P_dem = plant.P0 * power_ref * (1 + _ar1(rng, n_runs, n, noise.proc_P_rel, noise.ar_coef))

    T = np.empty((n_runs, n))
    P = np.empty((n_runs, n))
    T[:, 0] = plant.T0
    for k in range(n):
        P[:, k] = P_dem[:, k] * (1 + plant.alpha_T * (T[:, k] - plant.T0))
        if k + 1 < n:
            dT = (P[:, k] - m_true[:, k] * plant.cp * (T[:, k] - plant.T_in)) / plant.C
            T[:, k + 1] = T[:, k] + dT  # dt = 1 s (tau ~ 87 s, explicit Euler is stable)

    T_meas = T + drift + rng.normal(0, noise.sigma_T, size=T.shape)
    m_meas = m_true * (1 + rng.normal(0, noise.sigma_m_rel, size=T.shape))
    P_meas = P * (1 + rng.normal(0, noise.sigma_P_rel, size=T.shape))

    above = T >= plant.T_trip
    t_breach = np.where(above.any(axis=1), t[np.argmax(above, axis=1)], np.nan)

    return Batch(scenario, t, T, T_meas, m_meas, P_meas, m_true, P, t_fault, t_breach, meta)


def dt_expected_temperature(m_meas: np.ndarray, P_meas: np.ndarray,
                            plant: PlantParams = PLANT, smooth: float = 0.05) -> np.ndarray:
    """Digital-twin prediction of outlet temperature driven by *measured* flow and power
    (Eq. 1 integrated online with exponentially smoothed inputs). Used for the residual feature."""
    n_runs, n = m_meas.shape
    T = np.empty((n_runs, n))
    T[:, 0] = plant.T0
    m_s = m_meas[:, 0].copy()
    P_s = P_meas[:, 0].copy()
    for k in range(n - 1):
        m_s += smooth * (m_meas[:, k] - m_s)
        P_s += smooth * (P_meas[:, k] - P_s)
        T[:, k + 1] = T[:, k] + (P_s - m_s * plant.cp * (T[:, k] - plant.T_in)) / plant.C
    return T


if __name__ == "__main__":
    print(f"T0 = {PLANT.T0:.2f} degC, tau = {PLANT.tau:.1f} s")
    for s in SCENARIOS:
        b = simulate(s, 20, seed=1)
        nb = np.isfinite(b.t_breach).sum()
        print(f"{s:18s} Tmax_true={b.T_true.max():6.1f}  breached={nb}/20  "
              f"median(t_breach - t_fault)={np.nanmedian(b.t_breach - b.t_fault) if nb else float('nan'):.0f} s")
