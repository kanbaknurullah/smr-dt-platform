import pandas as pd
import matplotlib.pyplot as plt
from bsts_forecast import BSTSLocalLinearTrend

df = pd.read_csv("data/smr_telemetry_medium_1min_1year.csv")
y = df["core_outlet_temp"].values

model = BSTSLocalLinearTrend()
model.fit(y[:1500])

mean_f, var_f = model.forecast(300)
std = var_f ** 0.5

plt.figure(figsize=(10,5))
plt.plot(y[:1500], label="Observed")
plt.plot(range(1500, 1800), mean_f, label="Forecast")
plt.fill_between(
    range(1500,1800),
    mean_f - 1.96*std,
    mean_f + 1.96*std,
    alpha=0.3,
    label="95% CI"
)
plt.axhline(320, linestyle="--", label="Safety limit")
plt.axvline(1200, linestyle=":", color="red", label="Degradation onset")

plt.legend()
plt.title("BSTS Probabilistic Forecast")
plt.savefig("results/figure3_bsts_forecast.png", dpi=300)
plt.show()