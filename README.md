# Bank Message Helper

A small tool that helps bank support staff handle customer messages.

- An **ML model** on Amazon SageMaker chooses the team: card, transfer, top-up or account.
- A **foundation model** (Google Gemini) writes a short summary and a safe next step.
- A **staff member** always checks the result. If anything fails, the message goes to a person.

This is a student project for the Applied AI Deployment assessment. All personal details in the examples are fake.

**Why Gemini?** Amazon Nova was the first choice, but the Bedrock model limits on the new AWS account were 0. Gemini is also a managed foundation model. The app can change to Nova with one setting (`FoundationModelProvider`). The Bedrock guardrail still checks the message and the answer.

## Architecture

### Part A: train, approve and deploy the ML model

```mermaid
flowchart LR
  DATA[BANKING77 data<br/>grouped into 4 teams] --> TRAIN
  subgraph PIPE[SageMaker Pipeline]
    TRAIN[Train] --> EVAL[Test on<br/>3,078 new messages] --> RULES{All 3 release<br/>rules passed?}
  end
  RULES -- No --> STOP[Run fails<br/>nothing is registered]
  RULES -- Yes --> REG[Model Registry<br/>waiting for approval]
  REG --> PERSON[A person reviews<br/>and approves]
  PERSON --> CD[GitHub Actions<br/>deploy workflow]
  CD --> CHECK[Check approval again]
  CHECK --> END[SageMaker<br/>serverless endpoint]
  END --> VERIFY[Check the version, a known message<br/>and that unsigned requests get 403]
```

### Part B: handle one customer message

```mermaid
flowchart TD
  STAFF[Signed request] --> API[API Gateway<br/>IAM sign-in]
  API -- not signed --> NO[403]
  API --> HIDE[Lambda<br/>hide personal details]
  HIDE --> SAVE[(DynamoDB<br/>save hidden version first)]
  SAVE --> URGENT[Urgent rule<br/>lost card, fraud]
  SAVE --> ML[SageMaker endpoint<br/>choose the team]
  ML --> IN[Bedrock guardrail<br/>check the message]
  IN --> FM[Gemini<br/>summary and next step]
  FM --> VALID[Check the answer<br/>one retry]
  VALID --> OUT[Bedrock guardrail<br/>check the answer]
  OUT --> RESULT[Team, priority and draft<br/>for a staff member]
  ML -. fails or not sure .-> HAND[A person handles<br/>the message]
  IN -. blocked or fails .-> HAND
  FM -. fails .-> HAND
  VALID -. not valid .-> HAND
  OUT -. blocked .-> HAND
```

The results of all tests are in [docs/evidence](docs/evidence/README.md). The design choices are in the [decision note](docs/decision-note.md) ([PDF](docs/decision-note.pdf)). The project idea is in the [proposal](docs/proposal.md).

## Folders

| Folder | What is inside |
|---|---|
| `ml/` | Data preparation, training, testing, release rules and serving code |
| `pipeline/` | SageMaker pipeline definition and the script that runs it |
| `deploy/` | Deploys an approved model and checks it |
| `app/` | Lambda code: privacy, safety checks and service calls |
| `infra/` | CloudFormation templates |
| `.github/workflows/` | Test, train and deploy workflows |
| `data/` | Training and test messages |
| `tests/` | Local tests, including the rejected bad model |
| `docs/` | Decision note and evidence |

## Run the tests on your computer

You need Python 3.13. No AWS account is needed.

```
python -m venv .venv
.venv\Scripts\activate          (on Mac or Linux: source .venv/bin/activate)
pip install -r requirements-dev.txt
python -m pytest -q -rP
```

The test `test_bad_model_is_rejected` trains a model with mixed-up labels and shows that the release rules reject it.

## Set up AWS

You need the AWS CLI, an AWS account and a Gemini API key. The project uses the Mumbai region (`ap-south-1`).

1. Sign in: `aws login`
2. Create a private S3 bucket for the project.
3. Save the Gemini key in Parameter Store as a `SecureString` named `/bank-message-helper/gemini-api-key`. Never put it in a file.
4. Create the shared resources:
   ```
   aws cloudformation deploy --region ap-south-1 --stack-name bank-message-helper-platform --template-file infra/platform.yaml --capabilities CAPABILITY_IAM --parameter-overrides Bucket=YOUR_BUCKET GitHubRepository=OWNER@OWNER_ID/REPOSITORY@REPOSITORY_ID
   ```
   GitHub uses the ID numbers for repositories created after 15 July 2026. Older repositories use `OWNER/REPOSITORY`.
5. In GitHub, open **Settings > Secrets and variables > Actions > Variables** and add these values from the stack outputs: `AWS_TRAIN_ROLE_ARN`, `AWS_DEPLOY_ROLE_ARN` and `SAGEMAKER_ROLE_ARN`.
6. Create the app. Use the guardrail values from the stack outputs:
   ```
   aws cloudformation package --region ap-south-1 --template-file infra/app.yaml --s3-bucket YOUR_BUCKET --s3-prefix app --output-template-file app-packaged.yaml
   aws cloudformation deploy --region ap-south-1 --stack-name bank-message-helper-app --template-file app-packaged.yaml --capabilities CAPABILITY_IAM CAPABILITY_AUTO_EXPAND --parameter-overrides GuardrailId=... GuardrailArn=... GuardrailVersion=...
   ```

## Train, approve and deploy a model

1. Run the GitHub workflow **Train a new model version**, or run `python pipeline/run_pipeline.py v1 --wait`.
2. Read the test report, then approve the version in the SageMaker Model Registry.
3. Run the GitHub workflow **Deploy an approved model** with the ARN of that version.

To roll back, run step 3 again with the ARN of an older approved version.

## Try the app

```
python scripts/send_message.py "My name is Nimal Perera, account 1234567890. My card was stolen."
python scripts/send_message.py "I lost my card" --unsigned
```

The first request works. The second one has no signature, so it gets HTTP 403.

To show a foundation model failure, run `python scripts/demo_failure.py on`. Run it again with `off` when you finish.

## Reused work and what is new in this project

| Reused | Source | Licence |
|---|---|---|
| TF-IDF and logistic regression model, reading the model archive, pipeline structure, approval and version checks | [SageMaker workshop](https://github.com/rav94/sagemaker-ai-signal-to-action-workshop) | MIT |
| Idea of checking JSON fields and word limits, and the forced failure setting | [Bedrock workshop](https://github.com/rav94/ai-signal-insight-action-workshop) | MIT |
| Customer messages, in `data/` | [BANKING77](https://huggingface.co/datasets/PolyAI/banking77) by PolyAI | CC BY 4.0 |

`data/synthetic_messages.json` has made-up messages with fake personal details. It is used to test the privacy and urgent rules.

Changes to the data: the 77 labels were grouped into four teams, an urgent column was added, 1,000 training messages were chosen for each team (1,500 for card, with all urgent messages), and repeated test messages were removed.

New in this project: the bank use case, team groups and urgent rule, three release rules, the rejected model test, training as a processing job, the serverless endpoint, hiding personal details, the bank safety rules, the Gemini connection, the failure handling and the tests.

## Clean up

Delete the endpoint first, then the other parts:

```
aws cloudformation delete-stack --region ap-south-1 --stack-name bank-message-helper-endpoint
aws cloudformation delete-stack --region ap-south-1 --stack-name bank-message-helper-app
```

Delete the model versions in the Model Registry and the files in the bucket. Then delete the `bank-message-helper` pipeline, the `bank-message-helper-platform` stack, the bucket and the saved Gemini key.
