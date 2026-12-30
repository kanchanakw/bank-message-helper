"""Train the message classifier and package it for SageMaker.

The TF-IDF and logistic regression model follows the workshop's src/train.py (MIT licence).
"""

import argparse
import csv
from pathlib import Path
import random
import shutil
import tarfile
import tempfile

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument(
        "--break-labels", action="store_true",
        help="mix up the labels to make a bad model for the release gate test",
    )
    args = parser.parse_args()

    with args.data.open(newline="", encoding="utf-8") as source:
        rows = list(csv.DictReader(source))
    texts = [row["text"] for row in rows]
    teams = [row["team"] for row in rows]
    if args.break_labels:
        random.Random(42).shuffle(teams)

    model = Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=2)),
        ("classifier", LogisticRegression(max_iter=1000, C=5.0, random_state=42)),
    ])
    model.fit(texts, teams)

    args.out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        package = Path(folder)
        joblib.dump(model, package / "model.joblib")
        (package / "version.txt").write_text(args.version, encoding="utf-8")
        (package / "code").mkdir()
        shutil.copy(Path(__file__).with_name("inference.py"), package / "code" / "inference.py")
        with tarfile.open(args.out / "model.tar.gz", "w:gz") as archive:
            for name in ("model.joblib", "version.txt", "code"):
                archive.add(package / name, arcname=name)
    print(f"Trained version {args.version} with {len(rows)} messages")


if __name__ == "__main__":
    main()
