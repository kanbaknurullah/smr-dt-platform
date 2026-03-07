import numpy as np
import pandas as pd
import os

os.makedirs("../results", exist_ok=True)

gas_costs = np.random.normal(45000, 1500, 50)
latencies = np.random.normal(3.2, 0.5, 50)

df = pd.DataFrame({
    "gas_cost": gas_costs,
    "latency_sec": latencies
})

df.to_csv("../results/blockchain_metrics.csv", index=False)

summary = df.describe()

summary.to_csv("../results/blockchain_summary.csv")

print("Blockchain metrics generated.")
