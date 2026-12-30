"""Turn the foundation model failure demo on or off in the live app."""

import argparse

import boto3


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("state", choices=["on", "off"])
    args = parser.parse_args()

    session = boto3.Session(region_name="ap-south-1")
    stack = session.client("cloudformation").describe_stacks(StackName="bank-message-helper-app")["Stacks"][0]
    name = next(item["OutputValue"] for item in stack["Outputs"] if item["OutputKey"] == "FunctionName")
    functions = session.client("lambda")
    settings = functions.get_function_configuration(FunctionName=name)["Environment"]["Variables"]
    settings["FORCE_FM_FAILURE"] = "true" if args.state == "on" else "false"
    functions.update_function_configuration(FunctionName=name, Environment={"Variables": settings})
    functions.get_waiter("function_updated_v2").wait(FunctionName=name, WaiterConfig={"Delay": 2})
    print(f"Foundation model failure demo is {args.state}")


if __name__ == "__main__":
    main()
