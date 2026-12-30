"""Test a packaged model and write the scores used by the release gate.

Reading the model from its archive follows the workshop's src/evaluate.py (MIT licence).
"""

import argparse
import csv
import io
import json
from pathlib import Path
import tarfile

import joblib
from sklearn.metrics import accuracy_score, recall_score


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()

    with tarfile.open(args.model, "r:gz") as archive:
        model = joblib.load(io.BytesIO(archive.extractfile("model.joblib").read()))
        version = archive.extractfile("version.txt").read().decode("utf-8").strip()

    with args.data.open(newline="", encoding="utf-8") as source:
        rows = list(csv.DictReader(source))
    expected = [row["team"] for row in rows]
    predicted = list(model.predict([row["text"] for row in rows]))
    teams = sorted(set(expected))
    recalls = recall_score(expected, predicted, labels=teams, average=None, zero_division=0)
    urgent = [guess == row["team"] for row, guess in zip(rows, predicted) if row["urgent"] == "yes"]

    report = {
        "version": version,
        "test_messages": len(rows),
        "urgent_test_messages": len(urgent),
        "metrics": {
            "accuracy": round(float(accuracy_score(expected, predicted)), 4),
            "lowest_team_recall": round(float(min(recalls)), 4),
            "urgent_recall": round(sum(urgent) / len(urgent), 4),
        },
        "recall_by_team": {team: round(float(value), 4) for team, value in zip(teams, recalls)},
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
