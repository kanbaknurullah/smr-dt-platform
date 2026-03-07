import pandas as pd
import os
from sklearn.svm import OneClassSVM

os.makedirs("../results", exist_ok=True)

df = pd.read_csv("../data/smr_telemetry.csv")

features = df[["temperature", "pressure", "flow_rate"]]

model = OneClassSVM(nu=0.01, kernel="rbf", gamma="scale")

model.fit(features[:2000])

predictions = model.predict(features)

df["predicted_anomaly"] = [1 if p == -1 else 0 for p in predictions]

df.to_csv("../results/anomaly_results.csv", index=False)

print("Anomaly detection complete.")
