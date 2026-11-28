"""0D lumped-parameter SMR primary-system model used by the live simulator.

Manuscript Eqs. 1-3 and Table 3; same parameters as experiments_v2/src/smr_model.py:
    C dT/dt = P - m * cp * (T - T_in),   P = P0 * (1 + alpha_T * (T - T0))

The demo cycle is nominal operation, then a linear pump degradation from 100 % to
F_END of nominal flow over RAMP_S seconds starting at ONSET_S, then a hold until the
cycle restarts. The same class drives the live simulator (main.py) and the offline
monitor replay (experiments_v2/src/run_monitor_replay.py), so both see identical
telemetry for a given random generator.
"""
import random

P0 = 160e6         # W
C = 3.5e8          # J/K
CP = 5.2e3         # J/(kg K)
M0 = 770.0         # kg/s
T_IN = 265.0       # degC
ALPHA_T = -3.5e-4  # 1/K
T0 = T_IN + P0 / (M0 * CP)   # ~305 degC


class Plant:
    def __init__(self, onset_s: float, ramp_s: float, flow_end: float, rng: random.Random | None = None):
        self.onset_s = onset_s
        self.ramp_s = ramp_s
        self.flow_end = flow_end
        self.rng = rng or random.Random()
        self.temp = T0      # true core-outlet temperature [degC]
        self.power = P0     # true thermal power [W]

    def flow_fraction(self, t_cycle: float) -> float:
        if self.ramp_s <= 0:
            return 1.0
        r = min(max((t_cycle - self.onset_s) / self.ramp_s, 0.0), 1.0)
        return 1.0 - (1.0 - self.flow_end) * r

    def step(self, t_cycle: float) -> dict:
        """Advance 1 s and return the measured signals (rounded as sent to the backend)."""
        g = self.rng.gauss
        if t_cycle < 1.5:   # new cycle: plant restored to nominal
            self.temp = T0
        m_true = M0 * self.flow_fraction(t_cycle) * (1 + g(0, 0.003))
        self.power = P0 * (1 + ALPHA_T * (self.temp - T0)) * (1 + g(0, 0.002))
        self.temp += (self.power - m_true * CP * (self.temp - T_IN)) / C   # dt = 1 s

        flux = self.power / P0 * 0.8
        pressure = 15.0 + (self.temp - T0) * 0.02 + g(0, 0.01)
        temp_meas = self.temp + g(0, 0.3)
        flow_meas = m_true * (1 + g(0, 0.01))
        return {
            "core_outlet_temp_C": round(temp_meas, 2),
            "primary_pressure_MPa": round(pressure, 3),
            "primary_flow_kg_s": round(flow_meas, 2),
            "neutron_flux_proxy": round(flux, 3),
            "power_MWth": round(self.power / 1e6 * (1 + g(0, 0.005)), 2),
        }
