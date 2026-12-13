"""
CropPulse – Phase 1 Exploratory Data Analysis (EDA)
Inspects the AgriDataValue environmental disease risk dataset and NLP farmer query dataset.
Saves summary statistics and visualizations to ai_models/saved_models/risk_eda/.
"""

import json
import os
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns

RISK_CSV = "datasets/risk/agridatavalue_vine_disease_risk.csv"
NLP_CSV = "datasets/nlp/farmer_queries.csv"
OUT_DIR = "ai_models/saved_models/risk_eda"


def run_eda():
    os.makedirs(OUT_DIR, exist_ok=True)

    # 1. Load & validate risk dataset
    df = pd.read_csv(RISK_CSV)
    nlp_df = pd.read_csv(NLP_CSV)

    summary = {
        "risk_dataset": {
            "path": RISK_CSV,
            "rows": int(len(df)),
            "columns": list(df.columns),
            "missing_values": {k: int(v) for k, v in df.isna().sum().items()},
            "duplicate_rows": int(df.duplicated().sum()),
            "date_range": {"min": str(df["date"].min()), "max": str(df["date"].max())},
            "disease_present_counts": {str(k): int(v) for k, v in df["disease_present"].value_counts().items()},
            "active_disease_count_dist": {str(k): int(v) for k, v in df["active_disease_count"].value_counts().sort_index().items()},
            "numeric_summary": df[["temperature", "temp_min", "temp_max", "humidity", "hum_min", "hum_max", "rainfall"]].describe().round(3).to_dict(),
        },
        "nlp_dataset": {
            "path": NLP_CSV,
            "rows": int(len(nlp_df)),
            "duplicate_queries": int(nlp_df["query"].str.lower().str.strip().duplicated().sum()),
            "missing_values": {k: int(v) for k, v in nlp_df.isna().sum().items()},
            "intent_counts": {str(k): int(v) for k, v in nlp_df["intent"].value_counts().items()},
        },
    }

    with open(os.path.join(OUT_DIR, "eda_summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    # 2. Class distribution plot
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
    counts = df["disease_present"].value_counts().sort_index()
    axes[0].bar(["No Disease (0)", "Disease Present (1)"], [counts.get(0, 0), counts.get(1, 0)], color=["#2e7d32", "#c62828"])
    axes[0].set_title("AgriDataValue Daily Disease Occurrence")
    axes[0].set_ylabel("Days")

    monthly_rate = df.groupby("month")["disease_present"].mean() * 100
    axes[1].bar(monthly_rate.index.astype(str), monthly_rate.values, color="#1565c0")
    axes[1].set_title("Disease Occurrence Rate by Month (%)")
    axes[1].set_xlabel("Month")
    axes[1].set_ylabel("% of Days with Disease")
    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "risk_class_and_monthly_distribution.png"), dpi=150)
    plt.close()

    # 3. Environmental feature distribution & correlation heatmap
    num_cols = ["temperature", "temp_min", "temp_max", "humidity", "hum_min", "hum_max", "rainfall", "month", "disease_present"]
    fig, ax = plt.subplots(figsize=(9, 7))
    corr = df[num_cols].corr()
    sns.heatmap(corr, annot=True, fmt=".2f", cmap="RdBu_r", center=0, ax=ax)
    ax.set_title("Feature Correlation Matrix (AgriDataValue Original IoT Data)")
    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "risk_correlation_heatmap.png"), dpi=150)
    plt.close()

    print("=== Phase 1 EDA Complete ===")
    print(f"Risk rows: {len(df)}, Positive rate: {df['disease_present'].mean():.1%}, Missing: {int(df.isna().sum().sum())}")
    print(f"NLP rows: {len(nlp_df)}, Duplicate queries: {summary['nlp_dataset']['duplicate_queries']}")
    print(f"Saved EDA summary and plots to {OUT_DIR}")


if __name__ == "__main__":
    run_eda()
