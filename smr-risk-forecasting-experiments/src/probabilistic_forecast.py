import numpy as np
import pandas as pd
from scipy.stats import norm
import os

os.makedirs("../results", exist_ok=True)

df = pd.read_csv("../data/smr_telemetry.csv")

data = df["temperature"].values[:3000]

mu = np.mean(data)
sigma = np.std(data)

threshold = 300

risk_probability = 1 - norm.cdf(threshold, mu, sigma)

with open("../results/risk_probability.txt", "w") as f:
    f.write(f"Risk Probability: {risk_probability}")

print("Forecast complete.")
