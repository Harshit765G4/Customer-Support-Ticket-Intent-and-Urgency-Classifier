# Local FastAPI integration (experimental)

This patch adds an HTTP API around the existing multi-task DistilBERT service. It does not modify the TF-IDF pipeline, training scripts, dataset files, or saved V1/V2/V3 checkpoints.

## Install optional API dependencies

Activate the project's existing `.venv`, then run:

```powershell
python -m pip install -r requirements-api.txt
python -m pip check
```

The existing ML dependencies (PyTorch and Transformers) must already be installed as they are for the CLI inference command.

## Start locally with V3

From the repository root:

```powershell
$env:CUSTOMER_SUPPORT_MODEL_DIR = "experiments/multitask_distilbert_v3"
$env:CUSTOMER_SUPPORT_DEVICE = "auto"
python -m uvicorn src.api.app:app --host 127.0.0.1 --port 8000
```

The first `/predict` request loads the checkpoint. Subsequent requests reuse the same in-memory model. To test V1 or V2 instead, change `CUSTOMER_SUPPORT_MODEL_DIR` before starting the server:

```powershell
$env:CUSTOMER_SUPPORT_MODEL_DIR = "experiments/multitask_distilbert_v1"
# or experiments/multitask_distilbert_v2
```

## Endpoints

- `GET http://127.0.0.1:8000/health` — process/model-loaded status.
- `GET http://127.0.0.1:8000/metadata` — supported classes, department mapping and experimental status.
- `POST http://127.0.0.1:8000/predict` — classify one ticket.
- `GET http://127.0.0.1:8000/docs` — interactive Swagger UI.

Example request:

```powershell
$body = @{
    text = "I have contacted customer support three times, but nobody has resolved my issue."
} | ConvertTo-Json

Invoke-RestMethod -Uri "http://127.0.0.1:8000/predict" `
    -Method Post -ContentType "application/json" -Body $body
```

The response contains intent probabilities, urgency probabilities, suggested department, model version and review reasons.

## Safety and scope

- Every prediction is marked `review_required: true`.
- Confidence is not calibrated; no automatic-routing threshold is configured.
- Critical urgency is masked if absent from the selected checkpoint's training data.
- The V1/V2/V3 datasets and checkpoints are experimental weak-label experiments, not production-approved models.
- The service does not persist ticket text or prediction history.
- Do not expose this unauthenticated development API to the public internet. It binds to `127.0.0.1` in the supplied command. Before production exposure, add authentication/authorization, rate limiting, HTTPS, audit controls, retention/privacy policy, and a human-review workflow.
- CORS is restricted by default to local Vite origins (`localhost:5173` and `127.0.0.1:5173`). Override with comma-separated `CUSTOMER_SUPPORT_CORS_ORIGINS` only when needed.

## Tests

```powershell
python -m pytest -q
```

The API tests use a fake predictor, so they do not load a multi-gigabyte model or require CUDA. A real checkpoint smoke test should be performed after starting the API locally.
