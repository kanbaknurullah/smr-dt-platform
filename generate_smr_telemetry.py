import numpy as np
import pandas as pd
import os

np.random.seed(42)

# =========================================================
# CONFIGURABLE EXPERIMENT SETTINGS
# =========================================================

CONFIGS = {
    "short_1hz_2hours": {
        "seconds": 2 * 3600,
        "dt": 1,
    },
    "medium_1min_1year": {
        "seconds": 365 * 24 * 3600,
        "dt": 60,
    },
    "long_5min_5years": {
        "seconds": 5 * 365 * 24 * 3600,
        "dt": 300,
    },
}

# =========================================================
# SMR TELEMETRY SYNTHESIS (PHYSICS-AWARE)
# =========================================================

def generate_dataset(total_seconds, dt, name):

    steps = total_seconds // dt
    t = np.arange(steps)

    # nominal conditions
    core_temp = 585 + 0.5*np.sin(t/200) + np.random.normal(0, 0.2, steps)
    pressure = 15.5 + 0.05*np.sin(t/150) + np.random.normal(0, 0.02, steps)
    flow_rate = 4800 + 10*np.sin(t/300) + np.random.normal(0, 3, steps)

    # -----------------------------------------------------
    # LOFA degradation (paper requirement)
    # occurs at 20% of timeline
    # -----------------------------------------------------
    degradation_start = int(0.2 * steps)

    for i in range(degradation_start, steps):
        flow_rate[i] -= 0.02 * (i - degradation_start) * dt
        core_temp[i] += 0.003 * (i - degradation_start) * dt

    df = pd.DataFrame({
        "timestamp": t * dt,
        "core_outlet_temp_C": core_temp,
        "pressure": pressure,
        "coolant_flow_rate": flow_rate
    })

    return df

# =========================================================
# MAIN
# =========================================================

os.makedirs("data", exist_ok=True)

for name, cfg in CONFIGS.items():
    print(f"\nGenerating: {name}")

    df = generate_dataset(cfg["seconds"], cfg["dt"], name)

    path = f"data/smr_telemetry_{name}.csv"
    df.to_csv(path, index=False)

    duration_days = cfg["seconds"] / 86400

    print(f"Saved: {path}")
    print(f"Rows: {len(df)}")
    print(f"Duration: {duration_days:.2f} days")

print("\n✅ All datasets generated")