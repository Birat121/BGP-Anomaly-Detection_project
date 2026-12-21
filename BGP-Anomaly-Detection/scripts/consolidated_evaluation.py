
import csv
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score,
    confusion_matrix, roc_auc_score, average_precision_score,
)

ROOT = Path(r"C:\BGP-Anomaly-Detection")
DATA = ROOT / "datasets"
OUTPUT = DATA / "consolidated_evaluation"
OUTPUT.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(ROOT / "scripts"))
from option_b_extract_features import (
    get_paths, extract_features, FEATURE_COLUMNS
)

ORIGINAL = DATA / "option_b_features_with_best_path.csv"
AUTOMATED = DATA / "automated_runs"

ATTACK_TYPES = {"prefix_hijack", "route_leak"}


def extract_automated():
    rows = []

    for scenario_dir in sorted(AUTOMATED.iterdir()):
        if not scenario_dir.is_dir():
            continue

        scenario = scenario_dir.name

        for run_dir in sorted(scenario_dir.iterdir()):
            if not run_dir.is_dir():
                continue

            # Each run is processed independently.
            # We do not invent transitions between unrelated runs.
            previous = None

            for phase_dir in sorted(run_dir.iterdir()):
                if not phase_dir.is_dir():
                    continue

                phase = phase_dir.name
                files = sorted(phase_dir.glob("*.json"))

                for file in files:
                    try:
                        data = json.loads(
                            file.read_text(encoding="utf-8")
                        )
                        current = get_paths(data)
                        features = extract_features(
                            current, previous
                        )
                        previous = current

                        label = int(
                            scenario in ATTACK_TYPES
                            and phase == "attack"
                        )

                        rows.append({
                            "source": "automated",
                            "experiment": scenario,
                            "run_id": run_dir.name,
                            "phase": phase,
                            "filename": file.name,
                            "label": label,
                            **features,
                        })
                    except Exception as error:
                        raise RuntimeError(
                            f"Failed processing {file}"
                        ) from error

    return pd.DataFrame(rows)


def metrics(name, y, predictions, scores):
    tn, fp, fn, tp = confusion_matrix(
        y, predictions, labels=[0, 1]
    ).ravel()

    result = {
        "model": name,
        "TN": int(tn),
        "FP": int(fp),
        "FN": int(fn),
        "TP": int(tp),
        "accuracy": accuracy_score(y, predictions),
        "precision": precision_score(
            y, predictions, zero_division=0
        ),
        "recall": recall_score(
            y, predictions, zero_division=0
        ),
        "f1": f1_score(
            y, predictions, zero_division=0
        ),
        "false_positive_rate": (
            fp / (fp + tn) if fp + tn else 0
        ),
        "roc_auc": (
            roc_auc_score(y, scores)
            if len(np.unique(y)) == 2 else np.nan
        ),
        "pr_auc": (
            average_precision_score(y, scores)
            if len(np.unique(y)) == 2 else np.nan
        ),
    }
    return result


def main():
    original = pd.read_csv(ORIGINAL)
    automated = extract_automated()

    if automated.empty:
        raise RuntimeError("No automated snapshots found")

    original["source"] = "original"
    original["run_id"] = original["experiment"]

    original["label"] = (
        (original["phase"] == "attack")
        & original["experiment"].isin([
            "prefix_hijack_01", "route_leak_02"
        ])
    ).astype(int)

    # Normal scenario phases are always normal.
    # Malicious labels apply only to attack phases
    # in prefix-hijack and route-leak scenarios.

    combined = pd.concat(
        [original, automated],
        ignore_index=True
    )

    combined.to_csv(
        OUTPUT / "combined_features.csv",
        index=False
    )

    print("\n=== DATASET SUMMARY ===")
    print("Original observations:", len(original))
    print("Automated observations:", len(automated))
    print("Combined observations:", len(combined))

    print("\n=== AUTOMATED SCENARIOS ===")
    print(
        automated.groupby(
            ["experiment", "phase", "label"]
        ).size().to_string()
    )

    # Compare identical feature vectors across collections.
    # This is an overlap audit, not proof of independence.
    def signatures(frame):
        return [
            tuple(
                round(float(value), 10)
                for value in values
            )
            for values in frame[FEATURE_COLUMNS].to_numpy()
        ]

    train_signatures = set(signatures(original))
    test_signatures = signatures(automated)
    overlaps = sum(
        signature in train_signatures
        for signature in test_signatures
    )

    print("\n=== FEATURE OVERLAP AUDIT ===")
    print(
        "Automated rows with feature vectors "
        "also present in original data:",
        overlaps
    )
    print(
        "Automated rows with unseen feature vectors:",
        len(test_signatures) - overlaps
    )

    # Original experiments are training data.
    # Automated experiments are held-out test data.
    X_train = original[FEATURE_COLUMNS].fillna(0)
    y_train = original["label"].astype(int)

    X_test = automated[FEATURE_COLUMNS].fillna(0)
    y_test = automated["label"].astype(int)

    rf = RandomForestClassifier(
        n_estimators=200,
        max_depth=8,
        min_samples_leaf=2,
        class_weight="balanced",
        random_state=42,
        n_jobs=1,
    )

    rf.fit(X_train, y_train)

    rf_scores = rf.predict_proba(X_test)[:, 1]
    rf_predictions = rf.predict(X_test)

    iso = IsolationForest(
        n_estimators=200,
        contamination=0.1,
        random_state=42,
        n_jobs=1,
    )

    iso.fit(X_train[y_train == 0])

    iso_scores = -iso.decision_function(X_test)
    iso_predictions = (
        iso.predict(X_test) == -1
    ).astype(int)

    results = [
        metrics(
            "Random Forest",
            y_test, rf_predictions, rf_scores
        ),
        metrics(
            "Isolation Forest",
            y_test, iso_predictions, iso_scores
        ),
    ]

    results_df = pd.DataFrame(results)
    results_df.to_csv(
        OUTPUT / "final_model_comparison.csv",
        index=False
    )

    predictions = automated[
        ["experiment", "run_id", "phase",
         "filename", "label"]
    ].copy()

    predictions["rf_prediction"] = rf_predictions
    predictions["rf_score"] = rf_scores
    predictions["if_prediction"] = iso_predictions
    predictions["if_score"] = iso_scores

    predictions.to_csv(
        OUTPUT / "predictions.csv",
        index=False
    )

    importance = pd.DataFrame({
        "feature": FEATURE_COLUMNS,
        "importance": rf.feature_importances_,
    }).sort_values(
        "importance", ascending=False
    )

    importance.to_csv(
        OUTPUT / "rf_feature_importance.csv",
        index=False
    )

    print("\n=== FINAL MODEL COMPARISON ===")
    print(results_df.round(4).to_string(index=False))

    print("\n=== PER-SCENARIO RESULTS ===")
    for model, column in [
        ("Random Forest", "rf_prediction"),
        ("Isolation Forest", "if_prediction"),
    ]:
        print(f"\n{model}")
        print(
            predictions.groupby(
                ["experiment", "phase"]
            )[column].agg(
                ["sum", "count"]
            ).to_string()
        )

    print("\n=== FEATURE IMPORTANCE ===")
    print(
        importance.round(5).to_string(index=False)
    )

    print("\n=== COMPLETED ===")
    print("Results saved to:", OUTPUT)


if __name__ == "__main__":
    main()
