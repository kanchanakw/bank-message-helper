"""Train real models and check that the release gate accepts a good one and rejects a bad one."""

import json
from pathlib import Path
import subprocess
import sys
import tarfile

import pytest

import gate
import inference
from labels import GROUPS, URGENT_LABELS

ROOT = Path(__file__).resolve().parents[1]


def run(script, *args):
    return subprocess.run(
        [sys.executable, str(ROOT / "ml" / script), *map(str, args)],
        capture_output=True, text=True, timeout=120,
    )


def train_and_check(folder, version, *extra):
    trained = run("train.py", "--data", ROOT / "data/train.csv", "--out", folder, "--version", version, *extra)
    assert trained.returncode == 0, trained.stderr
    report = folder / "evaluation.json"
    tested = run("evaluate.py", "--model", folder / "model.tar.gz", "--data", ROOT / "data/test.csv", "--report", report)
    assert tested.returncode == 0, tested.stderr
    return run("gate.py", report), json.loads(report.read_text())


def test_good_model_passes_and_serves_a_prediction(tmp_path):
    result, report = train_and_check(tmp_path, "good-1")
    assert result.returncode == 0, result.stdout
    assert report["urgent_test_messages"] > 100

    with tarfile.open(tmp_path / "model.tar.gz") as archive:
        archive.extractall(tmp_path / "model", filter="data")
    loaded = inference.model_fn(tmp_path / "model")
    message = inference.input_fn('{"message": "I lost my card, please send a new card"}', "application/json")
    answer = json.loads(inference.output_fn(inference.predict_fn(message, loaded), None)[0])
    assert answer["team"] == "card"
    assert answer["modelVersion"] == "good-1"


def test_bad_model_is_rejected(tmp_path):
    result, _ = train_and_check(tmp_path, "bad-1", "--break-labels")
    assert result.returncode == 1
    assert "REJECTED" in result.stdout
    print(result.stdout)


@pytest.mark.parametrize("name", list(gate.CRITERIA))
def test_one_low_score_is_enough_to_reject(name):
    metrics = dict(gate.CRITERIA)
    assert gate.failed_rules(metrics) == []
    metrics[name] -= 0.01
    assert len(gate.failed_rules(metrics)) == 1


def test_missing_score_is_rejected():
    assert gate.failed_rules({name: float("nan") for name in gate.CRITERIA})


def test_every_label_has_one_team():
    labels = [label for group in GROUPS.values() for label in group]
    assert len(labels) == len(set(labels)) == 77
    assert URGENT_LABELS <= GROUPS["card"]


@pytest.mark.parametrize("body", ['{"message": ""}', '{"message": 5}', '{}', '{"message": "%s"}' % ("a" * 2001)])
def test_model_refuses_bad_input(body):
    with pytest.raises(ValueError):
        inference.input_fn(body, "application/json")
