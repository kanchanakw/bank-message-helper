"""Check a test report against the release rules. Exit code 1 means "do not register".

The SageMaker pipeline uses the same release_criteria.json file for its own gate.
"""

import argparse
import json
from pathlib import Path

CRITERIA = json.loads(Path(__file__).with_name("release_criteria.json").read_text(encoding="utf-8"))


def failed_rules(metrics, criteria=CRITERIA):
    return [
        f"{name} is {metrics[name]}, but it must be at least {minimum}"
        for name, minimum in criteria.items()
        if not metrics[name] >= minimum
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    report = json.loads(args.report.read_text(encoding="utf-8"))
    problems = failed_rules(report["metrics"])
    if problems:
        print(f"REJECTED: version {report['version']} will not be registered")
        print("\n".join(f"- {problem}" for problem in problems))
        raise SystemExit(1)
    print(f"PASSED: version {report['version']} can be registered")


if __name__ == "__main__":
    main()
