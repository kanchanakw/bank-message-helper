"""Send one fake customer message to the live app and show the answer."""

import argparse
import json
import urllib.error
import urllib.request

import boto3
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest

REGION = "ap-south-1"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("message")
    parser.add_argument("--unsigned", action="store_true", help="send without AWS credentials (must fail)")
    args = parser.parse_args()

    session = boto3.Session(region_name=REGION)
    stack = session.client("cloudformation").describe_stacks(StackName="bank-message-helper-app")["Stacks"][0]
    url = next(item["OutputValue"] for item in stack["Outputs"] if item["OutputKey"] == "MessagesUrl")
    request = AWSRequest("POST", url, data=json.dumps({"message": args.message}),
                         headers={"Content-Type": "application/json"})
    if not args.unsigned:
        SigV4Auth(session.get_credentials(), "execute-api", REGION).add_auth(request)
    prepared = request.prepare()
    try:
        with urllib.request.urlopen(urllib.request.Request(
            url, data=prepared.body.encode() if isinstance(prepared.body, str) else prepared.body,
            headers=dict(prepared.headers), method="POST",
        ), timeout=35) as response:
            status, body = response.status, response.read()
    except urllib.error.HTTPError as error:
        status, body = error.code, error.read()
    print(f"HTTP {status}")
    print(json.dumps(json.loads(body), indent=2))


if __name__ == "__main__":
    main()
