import pandas as pd
import matplotlib.pyplot as plt
import os

os.makedirs("../figures", exist_ok=True)

df = pd.read_csv("../data/smr_telemetry.csv")

plt.figure(figsize=(10,6))

plt.plot(df.time, df.temperature)

plt.axhline(300)

plt.title("SMR Temperature and Safety Threshold")

plt.xlabel("Time")
plt.ylabel("Temperature")

plt.savefig("../figures/temperature_plot.png", dpi=300)

print("Figure created.")
