# Evidence

All personal details in these files are fake. AWS account numbers were removed.

## Part A: ML model

| Marking point | Evidence |
|---|---|
| Automated cloud ML pipeline | [Pipeline runs](09-pipeline-and-registry.txt), [GitHub training run for v2](03-github-train-v2.png), [pipeline code](../../pipeline/definition.py) |
| Registration gate and failure test | [Bad model rejected in a local test](05-local-tests.txt), [release rules](../../ml/release_criteria.json), [gate code](../../ml/gate.py) |
| Model registry, versions and approval | [Both versions approved](06-both-versions-approved.png), [first approval](01-model-approved.png), [registry details](09-pipeline-and-registry.txt) |
| Separate CI/CD deployment | [Deploy v1](02-github-deploy-v1.png), [deploy v2](07-github-deploy-v2.png), [workflow](../../.github/workflows/deploy.yml) |
| Authenticated inference and version check | [Live tests](04-live-app-tests.txt), test 5 shows the refused request. [Deployment checks](../../deploy/deploy_approved.py) |
| Rollback | [Decision note](../decision-note.md) |

## Part B: Foundation model

| Marking point | Evidence |
|---|---|
| Foundation model works | [Live tests](04-live-app-tests.txt), tests 1 to 3 |
| Output validation | [Validation code](../../app/checks.py), [app tests](../../tests/test_app.py), `test_bad_answers_are_refused` |
| Personal details hidden | [Live tests](04-live-app-tests.txt), test 1. [Privacy code](../../app/privacy.py), [synthetic test messages](../../data/synthetic_messages.json) |
| Guardrails | [Guardrail tests](10-guardrail-tests.txt), [live tests](04-live-app-tests.txt), test 4 |
| Safe failure | [Safe failure test](08-safe-failure.txt) |

The first pipeline run in the list failed at the last step because a permission was missing. It was added, and the next run worked.
