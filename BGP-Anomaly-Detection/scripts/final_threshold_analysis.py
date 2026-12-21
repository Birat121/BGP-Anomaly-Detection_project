
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    confusion_matrix
)

ROOT = Path(r"C:\BGP-Anomaly-Detection")
FOLDER = ROOT / "datasets" / "consolidated_evaluation"

df = pd.read_csv(FOLDER / "predictions.csv")

y_true = df["label"].astype(int).to_numpy()
scores = df["if_score"].astype(float).to_numpy()

# The saved IF score is -decision_function.
# Higher scores indicate greater anomaly.
# Threshold 0 reproduces the default IF predictions.
thresholds = np.unique(
    np.concatenate([
        [0.0],
        np.linspace(
            float(scores.min()),
            float(scores.max()),
            101
        )
    ])
)

results = []

for threshold in thresholds:
    y_pred = (scores > threshold).astype(int)

    tn, fp, fn, tp = confusion_matrix(
        y_true, y_pred, labels=[0, 1]
    ).ravel()

    results.append({
        "threshold": threshold,
        "accuracy": accuracy_score(y_true, y_pred),
        "precision": precision_score(
            y_true, y_pred, zero_division=0
        ),
        "recall": recall_score(
            y_true, y_pred, zero_division=0
        ),
        "f1": f1_score(
            y_true, y_pred, zero_division=0
        ),
        "false_positive_rate": (
            fp / (fp + tn) if fp + tn else 0
        ),
        "TP": tp,
        "FP": fp,
        "FN": fn,
        "TN": tn
    })

results_df = pd.DataFrame(results)

results_df.to_csv(
    FOLDER / "threshold_sensitivity.csv",
    index=False
)

# Diagnostic only: this uses test labels to find the
# best F1 threshold, so it is NOT a validated threshold.
best = results_df.sort_values(
    ["f1", "false_positive_rate"],
    ascending=[False, True]
).iloc[0]

default = results_df.loc[
    np.isclose(results_df["threshold"], 0.0)
].iloc[0]

print("\n=== DEFAULT THRESHOLD ===")
print(default.to_string())

print("\n=== BEST EXPLORATORY F1 THRESHOLD ===")
print(best.to_string())

print("\n=== TOP 10 THRESHOLDS ===")
print(
    results_df.sort_values(
        "f1", ascending=False
    ).head(10).round(4).to_string(index=False)
)

print("\nSaved:", FOLDER / "threshold_sensitivity.csv")
