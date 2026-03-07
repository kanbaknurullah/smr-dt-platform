import numpy as np
import pandas as pd
import os

np.random.seed(42)

os.makedirs("../data", exist_ok=True)

time_steps = 5000

temperature = []
pressure = []
flow_rate = []
true_anomaly = []

temp = 290
press = 155
flow = 4200

for t in range(time_steps):

    temp += np.random.normal(0, 0.05)
    press += np.random.normal(0, 0.02)
    flow += np.random.normal(0, 1.5)

    anomaly = 0

    # gradual degradation
    if t > 2000:
        temp += 0.01
        flow -= 0.5

    # severe anomaly
    if t == 3500:
        temp += 8
        press += 3
        anomaly = 1

    if temp > 300:
        anomaly = 1

    temperature.append(temp)
    pressure.append(press)
    flow_rate.append(flow)
    true_anomaly.append(anomaly)

df = pd.DataFrame({
    "time": range(time_steps),
    "temperature": temperature,
    "pressure": pressure,
    "flow_rate": flow_rate,
    "true_anomaly": true_anomaly
})

df.to_csv("../data/smr_telemetry.csv", index=False)

print("Telemetry dataset created.")
