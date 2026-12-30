# Technical Decision Note

**Goal.** Help bank support staff send each message to the right team, and give them a short draft. A staff member always makes the final decision.

**Main design choices**
- **SageMaker** has the pipeline, model registry and endpoint in one place. The model is simple (TF-IDF and logistic regression) because it is fast, cheap and easy to test.
- **Training runs as a processing job** inside the pipeline. The training job limit on my new AWS account was 0, but processing jobs were allowed.
- **The endpoint is serverless**, so it has no compute charge when nobody uses it. The first request can be slow.
- **Gemini is the foundation model.** Amazon Nova was my first choice, but the Bedrock model limits on my new account were 0. One setting (`FoundationModelProvider`) changes the app to Nova.

**When a model can be released**

| Rule | Minimum | Reason |
|---|---|---|
| Accuracy | 0.85 | Most messages must reach the right team the first time |
| Lowest recall of any team | 0.80 | One weak team must not be hidden by a good average |
| Recall for urgent messages | 0.90 | A lost card or unknown payment sent to the wrong team can cost the customer money |

The pipeline registers a model only if all three rules pass. A person must then approve it. The deployment is a separate GitHub workflow that checks the approval again. GitHub uses short-lived access, so no AWS keys are saved there.

**Foundation model safety**
- Names, emails, phone, card, account and NIC numbers are hidden before the message is saved or sent to any model. Name detection can miss some names, so the guardrail checks again. The ML model gets the text without the tags, because a tag such as [ACCOUNT] changed its choice in our tests.
- A Bedrock guardrail blocks attacks in the message and unsafe text in the answer.
- Our code refuses an answer that has wrong fields, is too long, has personal details, asks for a PIN or password, or promises a refund. It tries once more if there is time, then stops.
- Logs never contain the message or the answer.

**When something fails**

| Failure | What happens |
|---|---|
| ML model fails or is not sure | The message goes to manual review |
| Gemini or the guardrail fails, or the answer is unsafe | No draft is shown. The team and priority stay, with a note to handle it by hand |
| Database fails | HTTP 503, and no model is called |

The urgent rule does not use a model, so a stolen card is marked urgent even if both models fail.

**Rollback**
1. In the Model Registry, find the last good version and check that it is still approved.
2. Run the deploy workflow with the ARN of that version.
3. The workflow checks that the endpoint answers with the old version number, that a known lost card message goes to the card team, and that an unsigned request gets HTTP 403.
4. Mark the bad version as rejected, so it cannot be deployed again.

**Limits.** The data is public and in English only. A real bank would need its own data, a legal check before using an outside model, and regular checks of the model's scores.
