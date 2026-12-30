"""Upload the code and data, update the SageMaker pipeline and start one run."""

import argparse
import json
from pathlib import Path
import re
import time

import boto3

from definition import build

ROOT = Path(__file__).resolve().parents[1]
NAME = "bank-message-helper"
# AWS scikit-learn container for ap-south-1 (Mumbai).
IMAGE = "720646828776.dkr.ecr.ap-south-1.amazonaws.com/sagemaker-scikit-learn:1.2-1-cpu-py3"
FILES = [*sorted((ROOT / "ml").glob("*.py")), ROOT / "ml/release_criteria.json", *sorted((ROOT / "data").glob("t*.csv"))]


def platform_outputs(session):
    stack = session.client("cloudformation").describe_stacks(StackName=f"{NAME}-platform")["Stacks"][0]
    return {item["OutputKey"]: item["OutputValue"] for item in stack["Outputs"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", help="new model version, for example v1")
    parser.add_argument("--wait", action="store_true", help="wait for the result")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,40}", args.version):
        parser.error("use only letters, numbers, dots and dashes in the version")

    session = boto3.Session(region_name="ap-south-1")
    platform = platform_outputs(session)
    prefix = f"runs/{args.version}-{int(time.time())}"
    s3 = session.client("s3")
    for file in FILES:
        s3.upload_file(str(file), platform["Bucket"], f"{prefix}/{file.relative_to(ROOT).as_posix()}")

    sagemaker = session.client("sagemaker")
    settings = {
        "PipelineName": NAME,
        "PipelineDefinition": json.dumps(
            build(platform["Bucket"], prefix, IMAGE, platform["SageMakerRoleArn"], NAME)
        ),
        "RoleArn": platform["SageMakerRoleArn"],
    }
    try:
        sagemaker.update_pipeline(**settings)
    except sagemaker.exceptions.ResourceNotFound:
        sagemaker.create_pipeline(**settings)
    run = sagemaker.start_pipeline_execution(
        PipelineName=NAME,
        PipelineParameters=[{"Name": "ModelVersion", "Value": args.version}],
    )["PipelineExecutionArn"]
    print(f"Started run {run.rsplit('/', 1)[-1]} for version {args.version}")

    while args.wait:
        status = sagemaker.describe_pipeline_execution(PipelineExecutionArn=run)["PipelineExecutionStatus"]
        if status not in ("Executing", "Stopping"):
            steps = sagemaker.list_pipeline_execution_steps(PipelineExecutionArn=run)["PipelineExecutionSteps"]
            for step in reversed(steps):
                print(f"{step['StepName']}: {step['StepStatus']} {step.get('FailureReason', '')}")
            print(f"Pipeline: {status}")
            raise SystemExit(0 if status == "Succeeded" else 1)
        time.sleep(15)


if __name__ == "__main__":
    main()
