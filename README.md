# SupportIQ React dashboard patch

This patch adds a self-contained Vite + React frontend under `frontend/`. It does not overwrite the Python API, model checkpoints, datasets, training code, or existing tests.

## Requirements

- Node.js 20.19+ or 22.12+ (Vite 8 requirement)
- npm
- Existing FastAPI service running locally at `http://127.0.0.1:8000`

The package pins React 19.3.1, Vite 8.4.2 and `@vitejs/plugin-react` 6.3.1.

## Install and build (PowerShell)

Extract this patch into the repository root, then run:

```powershell
.\INSTALL_FRONTEND.ps1
```

Or install manually:

```powershell
cd frontend
Copy-Item .env.example .env
npm install
npm run build
npm run dev
```

Open `http://127.0.0.1:5173/`.

Keep the FastAPI server running in a separate PowerShell window:

```powershell
$env:CUSTOMER_SUPPORT_MODEL_DIR = "experiments/multitask_distilbert_v3"
$env:CUSTOMER_SUPPORT_DEVICE = "auto"
python -m uvicorn src.api.app:app --host 127.0.0.1 --port 8000
```

The existing API CORS defaults already permit `http://localhost:5173` and `http://127.0.0.1:5173`.

## Configure API URL

Edit `frontend/.env` if the FastAPI service uses another local address:

```env
VITE_API_BASE_URL=http://127.0.0.1:8000
```

Restart Vite after changing `.env`.

## Current functionality

- Checks `GET /health` and `GET /metadata`.
- Submits ticket text to `POST /predict`.
- Displays intent, intent probabilities, urgency, urgency probabilities, department, model version and review reasons.
- Keeps human review visibly mandatory and shows that confidence is not calibrated and Critical urgency is not trained.
- Includes four sample ticket prompts.
- Does not persist ticket text, predictions or review decisions. No review-submit or history endpoint exists in the current backend.
- The active model is selected by the FastAPI `CUSTOMER_SUPPORT_MODEL_DIR` environment variable before starting the backend; the UI does not switch checkpoints itself.

## Safety / scope

This is a local experimental dashboard. Do not expose the unauthenticated API to the public internet. Do not use model suggestions for unattended routing. The UI intentionally does not imply that a human reviewer has approved a ticket.
