"""Build the SageMaker pipeline: train, evaluate, check the rules, register.

The structure follows the workshop's scripts/pipeline-definition.py (MIT licence).
Our changes: training is a processing job because new AWS accounts can have a training job limit
of 0, there are three release rules, and we use the AWS scikit-learn container.
"""

import json
from pathlib import Path

CRITERIA = json.loads(
    (Path(__file__).resolve().parents[1] / "ml" / "release_criteria.json").read_text(encoding="utf-8")
)
INPUT = "/opt/ml/processing/input"
OUTPUT = "/opt/ml/processing/output"


def join(*values):
    return {"Std:Join": {"On": "/", "Values": list(values)}}


def build(bucket, code_prefix, image, role_arn, package_group):
    run_id = {"Get": "Execution.PipelineExecutionId"}
    model_folder = join(f"s3://{bucket}/models", run_id)
    model_file = join(f"s3://{bucket}/models", run_id, "model.tar.gz")
    report_folder = join(f"s3://{bucket}/evaluations", run_id)
    report_file = join(f"s3://{bucket}/evaluations", run_id, "evaluation.json")

    def s3_input(name, uri):
        return {
            "InputName": name,
            "S3Input": {
                "S3Uri": uri, "LocalPath": f"{INPUT}/{name}", "S3DataType": "S3Prefix",
                "S3InputMode": "File", "S3DataDistributionType": "FullyReplicated",
            },
        }

    def processing_step(name, instance, arguments, extra_inputs, output_uri, **options):
        return {
            "Name": name,
            "Type": "Processing",
            "Arguments": {
                "RoleArn": role_arn,
                "AppSpecification": {
                    "ImageUri": image,
                    "ContainerEntrypoint": ["python3", *arguments],
                },
                "ProcessingInputs": [
                    s3_input("code", f"s3://{bucket}/{code_prefix}/ml"),
                    s3_input("data", f"s3://{bucket}/{code_prefix}/data"),
                    *extra_inputs,
                ],
                "ProcessingOutputConfig": {"Outputs": [{
                    "OutputName": "result",
                    "S3Output": {"S3Uri": output_uri, "LocalPath": OUTPUT, "S3UploadMode": "EndOfJob"},
                }]},
                "ProcessingResources": {"ClusterConfig": {
                    "InstanceCount": 1, "InstanceType": instance, "VolumeSizeInGB": 10,
                }},
                "StoppingCondition": {"MaxRuntimeInSeconds": 900},
            },
            **options,
        }

    train = processing_step(
        "TrainModel", "ml.t3.large",
        [f"{INPUT}/code/train.py", "--data", f"{INPUT}/data/train.csv", "--out", OUTPUT,
         "--version", {"Get": "Parameters.ModelVersion"}],
        [], model_folder,
    )
    evaluate = processing_step(
        "EvaluateModel", "ml.t3.medium",
        [f"{INPUT}/code/evaluate.py", "--model", f"{INPUT}/model/model.tar.gz",
         "--data", f"{INPUT}/data/test.csv", "--report", f"{OUTPUT}/evaluation.json"],
        [s3_input("model", model_file)], report_folder,
        DependsOn=["TrainModel"],
        PropertyFiles=[{"PropertyFileName": "Report", "OutputName": "result", "FilePath": "evaluation.json"}],
    )
    register = {
        "Name": "RegisterModel",
        "Type": "RegisterModel",
        "Arguments": {
            "ModelPackageGroupName": package_group,
            "ModelApprovalStatus": "PendingManualApproval",
            "CustomerMetadataProperties": {"ModelVersion": {"Get": "Parameters.ModelVersion"}},
            "InferenceSpecification": {
                "Containers": [{
                    "Image": image,
                    "ModelDataUrl": model_file,
                    "Environment": {
                        "SAGEMAKER_PROGRAM": "inference.py",
                        "SAGEMAKER_SUBMIT_DIRECTORY": "/opt/ml/model/code",
                    },
                }],
                "SupportedContentTypes": ["application/json"],
                "SupportedResponseMIMETypes": ["application/json"],
                "SupportedRealtimeInferenceInstanceTypes": ["ml.t2.medium"],
            },
            "ModelMetrics": {"ModelQuality": {
                "Statistics": {"ContentType": "application/json", "S3Uri": report_file},
            }},
        },
    }
    gate = {
        "Name": "CheckReleaseRules",
        "Type": "Condition",
        "Arguments": {
            # Every condition must be true.
            "Conditions": [
                {
                    "Type": "GreaterThanOrEqualTo",
                    "LeftValue": {"Std:JsonGet": {
                        "PropertyFile": {"Get": "Steps.EvaluateModel.PropertyFiles.Report"},
                        "Path": f"metrics.{name}",
                    }},
                    "RightValue": minimum,
                }
                for name, minimum in CRITERIA.items()
            ],
            "IfSteps": [register],
            "ElseSteps": [{
                "Name": "RejectModel",
                "Type": "Fail",
                "Arguments": {"ErrorMessage": "The model did not pass every release rule. It was not registered."},
            }],
        },
    }
    return {
        "Version": "2020-12-01",
        "Parameters": [{"Name": "ModelVersion", "Type": "String"}],
        "Steps": [train, evaluate, gate],
    }
