import pandas as pd
import numpy as np
from bayesian_forecast import BayesianTrendModel

SAFE_TEMP = 320.0
FORECAST_HORIZON = 60  # seconds ahead

df = pd.read_csv("data/smr_telemetry.csv")

model = BayesianTrendModel()

early_warnings = []
actual_breach_time = None

for i, row in df.iterrows():

    temp = row["core_outlet_temp_C"]

    pred, _ = model.update(temp)

    # forecast future
    f_mean, f_low, f_up = model.forecast(FORECAST_HORIZON)

    breach_prob = np.mean(f_up > SAFE_TEMP)

    # detect real breach
    if temp > SAFE_TEMP and actual_breach_time is None:
        actual_breach_time = i

    # probabilistic alert
    if breach_prob > 0.95:
        early_warnings.append(i)

# compute lead time
if early_warnings and actual_breach_time:
    lead_time = actual_breach_time - early_warnings[0]
else:
    lead_time = None

print("Lead time (seconds):", lead_time)