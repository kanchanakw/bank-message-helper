"""Code that the SageMaker scikit-learn container runs for each request."""

import json
from pathlib import Path

import joblib

MAX_CHARS = 2000


def model_fn(model_dir):
    folder = Path(model_dir)
    return {
        "model": joblib.load(folder / "model.joblib"),
        "version": (folder / "version.txt").read_text(encoding="utf-8").strip(),
    }


def input_fn(body, content_type):
    if content_type != "application/json":
        raise ValueError("Content-Type must be application/json")
    message = json.loads(body).get("message")
    if not isinstance(message, str) or not message.strip() or len(message) > MAX_CHARS:
        raise ValueError(f"message must be text with 1 to {MAX_CHARS} characters")
    return message


def predict_fn(message, loaded):
    scores = loaded["model"].predict_proba([message])[0]
    best = int(scores.argmax())
    return {
        "team": str(loaded["model"].classes_[best]),
        "score": round(float(scores[best]), 4),
        "modelVersion": loaded["version"],
    }


def output_fn(result, accept):
    return json.dumps(result), "application/json"
