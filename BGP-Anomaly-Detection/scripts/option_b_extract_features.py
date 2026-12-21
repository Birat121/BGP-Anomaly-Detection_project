
import csv
import json
from pathlib import Path

ROOT = Path(r"C:\BGP-Anomaly-Detection")
INPUT = ROOT / "datasets" / "verified_experiments"

# Preserve the previous feature dataset
OUTPUT = ROOT / "datasets" / "option_b_features_with_best_path.csv"

EXPERIMENTS = [
    "normal_link_failure_01",
    "normal_link_failure_02",
    "benign_policy_change_01",
    "route_leak_02",
    "prefix_hijack_01",
    "normal_diversity_01/automated_best_path_test",
]

NEW_EXPERIMENT = "normal_diversity_01/automated_best_path_test"

FEATURE_COLUMNS = [
    "prefix_count",
    "path_count",
    "avg_as_path_length",
    "max_as_path_length",
    "unique_next_hops",
    "moas_prefix_count",
    "paths_added",
    "paths_removed",
    "origin_set_changes",
    "best_path_changes",
    "prefix_appearances",
    "prefix_disappearances",
    "max_paths_per_prefix",
    "prefixes_with_multiple_paths",
    "max_alternative_paths",
    "new_path_to_multipath_prefix",
]


def get_paths(data):
    result = {}

    for prefix, entries in data.get("routes", {}).items():
        paths = set()
        origins = set()
        best_path = None

        for entry in entries:
            as_path = tuple(
                str(entry.get("path", "")).split()
            )

            next_hops = tuple(sorted(
                hop.get("ip")
                for hop in entry.get("nexthops", [])
                if hop.get("ip")
            ))

            path = (as_path, next_hops)
            paths.add(path)

            if as_path:
                origins.add(as_path[-1])

            flag = entry.get("bestpath")

            if flag is True or (
                isinstance(flag, dict)
                and flag.get("overall") is True
            ):
                best_path = path

        result[prefix] = {
            "paths": paths,
            "origins": origins,
            "best_path": best_path,
        }

    return result


def extract_features(current, previous):
    all_paths = []
    next_hops = set()

    for state in current.values():
        for as_path, hops in state["paths"]:
            all_paths.append(as_path)
            next_hops.update(hops)

    lengths = [len(path) for path in all_paths]

    path_counts = [
        len(state["paths"])
        for state in current.values()
    ]

    max_paths_per_prefix = max(
        path_counts, default=0
    )

    prefixes_with_multiple_paths = sum(
        count > 1 for count in path_counts
    )

    max_alternative_paths = max(
        (max(count - 1, 0) for count in path_counts),
        default=0
    )

    features = {
        "prefix_count": len(current),
        "path_count": len(all_paths),
        "avg_as_path_length": (
            sum(lengths) / len(lengths)
            if lengths else 0
        ),
        "max_as_path_length": max(lengths, default=0),
        "unique_next_hops": len(next_hops),
        "moas_prefix_count": sum(
            len(state["origins"]) > 1
            for state in current.values()
        ),
        "paths_added": 0,
        "paths_removed": 0,
        "origin_set_changes": 0,
        "best_path_changes": 0,
        "prefix_appearances": 0,
        "prefix_disappearances": 0,
        "max_paths_per_prefix": max_paths_per_prefix,
        "prefixes_with_multiple_paths":
            prefixes_with_multiple_paths,
        "max_alternative_paths": max_alternative_paths,
        "new_path_to_multipath_prefix": 0,
        "initial_snapshot": int(previous is None),
    }

    if previous is None:
        return features

    current_prefixes = set(current)
    previous_prefixes = set(previous)

    features["prefix_appearances"] = len(
        current_prefixes - previous_prefixes
    )

    features["prefix_disappearances"] = len(
        previous_prefixes - current_prefixes
    )

    empty_state = {
        "paths": set(),
        "origins": set(),
        "best_path": None,
    }

    for prefix in current_prefixes | previous_prefixes:
        now = current.get(prefix, empty_state)
        before = previous.get(prefix, empty_state)

        added_paths = now["paths"] - before["paths"]
        removed_paths = before["paths"] - now["paths"]

        features["paths_added"] += len(added_paths)
        features["paths_removed"] += len(removed_paths)

        features["origin_set_changes"] += int(
            now["origins"] != before["origins"]
        )

        features["best_path_changes"] += int(
            now["best_path"] != before["best_path"]
        )

        if len(before["paths"]) > 1:
            features["new_path_to_multipath_prefix"] += len(
                added_paths
            )

    return features


def get_phases(experiment):
    if experiment in (
        "benign_policy_change_01",
        NEW_EXPERIMENT,
    ):
        return [
            "baseline",
            "policy_change",
            "recovery",
        ]

    if experiment in (
        "route_leak_02",
        "prefix_hijack_01",
    ):
        return [
            "baseline",
            "attack",
            "recovery",
        ]

    return ["baseline"]


def feature_key(row):
    return tuple(
        round(float(row[column]), 10)
        for column in FEATURE_COLUMNS
    )


def main():
    rows = []

    for experiment in EXPERIMENTS:
        experiment_dir = INPUT / experiment
        previous = None

        if not experiment_dir.is_dir():
            raise FileNotFoundError(
                f"Experiment folder missing: {experiment_dir}"
            )

        for phase in get_phases(experiment):
            folder = experiment_dir / phase

            if not folder.is_dir():
                raise FileNotFoundError(
                    f"Phase folder missing: {folder}"
                )

            files = sorted(folder.glob("*.json"))

            if not files:
                raise FileNotFoundError(
                    f"No JSON snapshots found in: {folder}"
                )

            for file in files:
                try:
                    data = json.loads(
                        file.read_text(encoding="utf-8")
                    )

                    current = get_paths(data)

                    features = extract_features(
                        current,
                        previous,
                    )

                    rows.append({
                        "experiment": experiment,
                        "phase": phase,
                        "filename": file.name,
                        **features,
                    })

                    previous = current

                except (
                    OSError,
                    ValueError,
                    TypeError,
                    AttributeError,
                ) as error:
                    raise RuntimeError(
                        f"Error processing {file}: {error}"
                    ) from error

    if not rows:
        raise RuntimeError(
            "No snapshots processed"
        )

    OUTPUT.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with OUTPUT.open(
        "w",
        newline="",
        encoding="utf-8",
    ) as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=rows[0].keys(),
        )
        writer.writeheader()
        writer.writerows(rows)

    old_rows = [
        row for row in rows
        if row["experiment"] != NEW_EXPERIMENT
    ]

    new_rows = [
        row for row in rows
        if row["experiment"] == NEW_EXPERIMENT
    ]

    old_vectors = {
        feature_key(row) for row in old_rows
    }

    new_vectors = {
        feature_key(row) for row in new_rows
    }

    added_vectors = new_vectors - old_vectors

    print("\n=== FEATURE EXTRACTION COMPLETE ===")
    print("Total observations:", len(rows))
    print("Candidate ML features:", len(FEATURE_COLUMNS))
    print("Output:", OUTPUT)

    print("\n=== NEW BEST-PATH EXPERIMENT ===")
    print("Snapshots:", len(new_rows))
    print("Distinct feature vectors:", len(new_vectors))
    print(
        "Previously unseen feature vectors:",
        len(added_vectors),
    )

    print("\nBest-path changes by snapshot:")

    for row in new_rows:
        print(
            f"{row['phase']:15s} "
            f"{row['filename']:15s} "
            f"best_path_changes="
            f"{row['best_path_changes']}"
        )

    print("\nSnapshots by experiment and phase:")

    counts = {}

    for row in rows:
        key = (
            row["experiment"],
            row["phase"],
        )
        counts[key] = counts.get(key, 0) + 1

    for (experiment, phase), count in counts.items():
        print(
            f"{experiment} | {phase}: {count}"
        )


if __name__ == "__main__":
    main()
