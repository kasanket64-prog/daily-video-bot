# Evaluation and reproducibility

The current workflow prepares eligible GTA clips for individual owner approval. The broader content engine is a separate development direction.

## Evaluation plan

| Question | Method | Metric |
| --- | --- | --- |
| Source eligibility | Fixtures with valid and missing permission evidence | Incorrect acceptances and rejections |
| Editorial usefulness | Blind review of authorized candidate clips | Reviewer agreement and acceptance rate |
| Rendering reliability | Fixed authorized media and settings | Completion rate, duration, resource use |
| Approval enforcement | Offline state-transition tests | Unauthorized publication attempts blocked |
| Recovery behavior | Simulated provider failures and duplicate events | Duplicate attempts and recovery outcomes |

## Reproduction

Use an isolated environment with Python 3.11 and Node 22, matching the existing check workflow:

```sh
pip install -r requirements-live.txt
python -m unittest discover -s tests -v
node --test cloudflare/worker.test.mjs cloudflare/connect.test.mjs
```

Review tests for external side effects before execution. Never use live publishing credentials for offline evaluation. Record commit, dependencies, authorized media provenance, commands and actual outcomes. Platform integrations and live delivery require separate authorized verification.

## Evidence policy

Do not infer guaranteed views, revenue or virality from editorial scores. A public video URL is not reuse permission. Share only media and logs with appropriate rights and redaction. No new benchmark results are claimed here.
