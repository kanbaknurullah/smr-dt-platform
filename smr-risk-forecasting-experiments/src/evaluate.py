import pandas as pd
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score
import os

os.makedirs("../results", exist_ok=True)

df = pd.read_csv("../results/anomaly_results.csv")

accuracy = accuracy_score(df.true_anomaly, df.predicted_anomaly)
precision = precision_score(df.true_anomaly, df.predicted_anomaly)
recall = recall_score(df.true_anomaly, df.predicted_anomaly)
f1 = f1_score(df.true_anomaly, df.predicted_anomaly)

results = pd.DataFrame({
    "Metric": ["Accuracy", "Precision", "Recall", "F1"],
    "Value": [accuracy, precision, recall, f1]
})

results.to_csv("../results/metrics.csv", index=False)

# Lead time calculation
true_times = df[df.true_anomaly == 1]["time"]
pred_times = df[df.predicted_anomaly == 1]["time"]

if len(true_times) > 0 and len(pred_times) > 0:
    lead_time = true_times.iloc[0] - pred_times.iloc[0]
else:
    lead_time = None

with open("../results/lead_time.txt", "w") as f:
    f.write(f"Lead Time: {lead_time}")

print(results)
