import pandas as pd

FILE = "blockchain_metrics1.csv"

def main():
    df = pd.read_csv(FILE)

    if df.empty:
        print("No blockchain metrics found.")
        return

    # -----------------------------
    # Basic stats
    # -----------------------------
    success_rate = (df["status"] == "success").mean()

    results = {
        "tx_count": len(df),
        "success_rate": success_rate,
        "mean_gas_used": df["gasUsed"].astype(float).mean(),
        "mean_latency_ms": df["totalLatencyMs"].astype(float).mean(),
        "mean_submit_latency_ms": df["submitLatencyMs"].astype(float).mean(),
        "mean_confirm_latency_ms": df["confirmLatencyMs"].astype(float).mean(),
        "mean_tx_cost_eth": pd.to_numeric(df["txCostEth"], errors="coerce").mean(),
    }

    print("\n=== BLOCKCHAIN PERFORMANCE ===")
    for k, v in results.items():
        print(f"{k}: {v}")

    # Save for manuscript tables
    pd.DataFrame([results]).to_csv(
        "blockchain_performance_summary.csv",
        index=False
    )

    print("\nSaved: blockchain_performance_summary.csv")


if __name__ == "__main__":
    main()