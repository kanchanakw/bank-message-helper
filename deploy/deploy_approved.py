"""Deploy one approved model version, then check that the correct version is running.

To roll back, run this again with the ARN of an older approved version.
The approval check and version check follow the workshop's deploy-approved.sh (MIT licence).
"""

import argparse
import json
from pathlib import Path
import subprocess
import urllib.error
import urllib.request

import boto3

NAME = "bank-message-helper"
REGION = "ap-south-1"
TEMPLATE = Path(__file__).resolve().parents[1] / "infra" / "endpoint.yaml"
KNOWN_MESSAGE = "I lost my card, please block it"


def check_approved(package):
    """Stop unless a person approved this exact version."""
    if package["ModelApprovalStatus"] != "Approved" or package["ModelPackageStatus"] != "Completed":
        raise SystemExit(f"STOPPED: approval status is {package['ModelApprovalStatus']}, not Approved")
    return package["CustomerMetadataProperties"]["ModelVersion"]


def unsigned_status():
    request = urllib.request.Request(
        f"https://runtime.sagemaker.{REGION}.amazonaws.com/endpoints/{NAME}/invocations",
        data=json.dumps({"message": KNOWN_MESSAGE}).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.status
    except urllib.error.HTTPError as error:
        return error.code


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package_arn")
    parser.add_argument("--role-arn", required=True)
    args = parser.parse_args()
    if f":model-package/{NAME}/" not in args.package_arn:
        parser.error(f"use a version from the {NAME} model group")

    session = boto3.Session(region_name=REGION)
    package = session.client("sagemaker").describe_model_package(ModelPackageName=args.package_arn)
    version = check_approved(package)
    print(f"Approved version: {version}")

    subprocess.run([
        "aws", "cloudformation", "deploy", "--region", REGION,
        "--stack-name", f"{NAME}-endpoint", "--template-file", str(TEMPLATE),
        "--no-fail-on-empty-changeset", "--parameter-overrides",
        f"ModelPackageArn={args.package_arn}", f"SageMakerRoleArn={args.role_arn}",
    ], check=True)

    response = session.client("sagemaker-runtime").invoke_endpoint(
        EndpointName=NAME, ContentType="application/json", Body=json.dumps({"message": KNOWN_MESSAGE}),
    )
    answer = json.loads(response["Body"].read())
    print(f"Signed request: {answer}")
    if answer["modelVersion"] != version:
        raise SystemExit(f"FAILED: expected version {version}, but {answer['modelVersion']} answered")
    if answer["team"] != "card":
        raise SystemExit("FAILED: the lost card message did not go to the card team")
    status = unsigned_status()
    print(f"Request without a signature: HTTP {status}")
    if status != 403:
        raise SystemExit("FAILED: a request without a signature must get HTTP 403")
    print(f"VERIFIED: version {version} is running")


if __name__ == "__main__":
    main()
