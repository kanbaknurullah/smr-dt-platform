import numpy as np
import pandas as pd

np.random.seed(42)

SECONDS = 5000  # adjust later
t = np.arange(SECONDS)

# -----------------------------
# Nominal operating conditions
# -----------------------------
core_temp = 585 + 0.5*np.sin(t/200) + np.random.normal(0, 0.2, SECONDS)
pressure = 15.5 + 0.05*np.sin(t/150) + np.random.normal(0, 0.02, SECONDS)
flow_rate = 4800 + 10*np.sin(t/300) + np.random.normal(0, 3, SECONDS)

# -----------------------------
# Inject degradation at t=1200
# (as required by your PDF)
# -----------------------------
degradation_start = 1200
for i in range(degradation_start, SECONDS):
    flow_rate[i] -= 0.02 * (i - degradation_start)
    core_temp[i] += 0.003 * (i - degradation_start)

df = pd.DataFrame({
    "timestamp": t,
    "core_outlet_temp_C": core_temp,
    "pressure": pressure,
    "coolant_flow_rate": flow_rate
})

# -----------------------------
# Save to expected location
# -----------------------------
import os
os.makedirs("data", exist_ok=True)

df.to_csv("data/smr_telemetry.csv", index=False)

print("Saved data/smr_telemetry.csv")
print("Rows:", len(df))