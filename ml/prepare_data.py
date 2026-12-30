"""Create the project train and test files from the original BANKING77 files.

Training uses the same number of messages for each team. Testing keeps every row of the
original BANKING77 test file, so the test messages are never used for training.
"""

import argparse
import csv
from pathlib import Path
import random

from labels import GROUPS, TEAM_BY_LABEL, URGENT_LABELS

SEED = 42


def read_rows(path):
    with path.open(newline="", encoding="utf-8") as source:
        rows = list(csv.DictReader(source))
    unknown = {row["category"] for row in rows} - set(TEAM_BY_LABEL)
    if unknown:
        raise ValueError(f"Labels without a team: {sorted(unknown)}")
    return [
        {
            "text": " ".join(row["text"].split()),
            "team": TEAM_BY_LABEL[row["category"]],
            "urgent": "yes" if row["category"] in URGENT_LABELS else "no",
        }
        for row in rows
    ]


def balance(rows, per_team):
    chooser = random.Random(SEED)
    chosen = []
    for team in GROUPS:
        team_rows = [row for row in rows if row["team"] == team]
        if len(team_rows) < per_team:
            raise ValueError(f"Only {len(team_rows)} rows for {team}")
        chosen += chooser.sample(team_rows, per_team)
    chooser.shuffle(chosen)
    return chosen


def write_rows(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as target:
        writer = csv.DictWriter(target, fieldnames=["text", "team", "urgent"], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="folder with train.csv and test.csv")
    parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parents[1] / "data")
    parser.add_argument("--per-team", type=int, default=1000)
    args = parser.parse_args()

    train = balance(read_rows(args.source / "train.csv"), args.per_team)
    test = read_rows(args.source / "test.csv")
    train_texts = {row["text"].lower() for row in train}
    clean_test = [row for row in test if row["text"].lower() not in train_texts]
    write_rows(args.out / "train.csv", train)
    write_rows(args.out / "test.csv", clean_test)
    print(f"Train: {len(train)} | Test: {len(clean_test)} | Removed duplicates: {len(test) - len(clean_test)}")


if __name__ == "__main__":
    main()
