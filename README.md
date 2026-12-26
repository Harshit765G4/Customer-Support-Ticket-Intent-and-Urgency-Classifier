# SupportIQ — Customer Support Intent & Urgency Classifier

SupportIQ is an experimental customer-support ticket triage project. It predicts a primary ticket intent, estimates urgency, and suggests a support department. The demo is designed to assist a human reviewer; it is **not an autonomous ticket-routing or production decision system**.

> **Project status:** Working end-to-end prototype. The React dashboard is deployed on Vercel and calls a Gradio API hosted in a Hugging Face Space. The model is an experimental multi-task DistilBERT checkpoint trained on weakly mapped and first-pass annotated data. Every prediction is marked for human review. The evaluation is exploratory, not a gold-standard benchmark.

## SaaS implementation status

Stage 1.3 design is closed and Stage 2 implementation is underway on the `stage2/implementation-2026-12-26` branch. The new product API lives separately under `src/supportiq/`; it does not replace or silently promote the experimental classifier API under `src/api/`.

The current SaaS foundation includes PostgreSQL/SQLAlchemy/Alembic setup, initial global identity/workspace/session schema, RLS policies and security tests. User-facing login, MFA, RBAC, tickets, human review, triage, assignment and the SaaS frontend workflows are still implementation work. See [the local SaaS setup](docs/development/local-saas-setup.md) and [the Stage 2 implementation plan](docs/architecture/stage-2-implementation-plan.md).

Production customer data and model activation remain blocked pending applicable privacy/legal validation, dataset/model rights, independently adjudicated gold evaluation, all-class urgency coverage and production security review.

## Live demo

- **Dashboard:** https://supportiq-steel.vercel.app
- **Inference Space:** https://huggingface.co/spaces/HeyNerd04/supportiq-api
- **Source code:** https://github.com/Harshit765G4/Customer-Support-Ticket-Intent-and-Urgency-Classifier

The demo is intended for sample or synthetic tickets. **Do not submit real customer tickets, personal information, payment details, credentials, or confidential business data.** The inference Space is publicly accessible, and the current demo is not an authenticated multi-tenant service with production privacy and retention controls.

## What it predicts

| Output | Current taxonomy | Notes |
|---|---|---|
| Intent | `billing`, `technical`, `complaint`, `general` | One primary intent is predicted. |
| Urgency | `low`, `medium`, `high`, `critical` | `critical` was absent from the training labels and is masked from the current model's urgency output. |
| Department | Deterministic mapping from intent | This is a routing suggestion, not a separately trained prediction. |
| Human review | Required for every result | Confidence thresholds have not been calibrated; outputs must not be auto-approved. |

Explicit security, fraud, theft, or account-compromise cues are also routed to the human-review queue rather than a department suggestion. This safety guard is not a security classifier and does not make `critical` a learned urgency class.

The intent and urgency heads share a DistilBERT encoder. The service returns class probabilities, model version/scope metadata, review reasons, and the suggested department. The displayed probabilities are model softmax scores; they are **not calibrated probabilities** and must not be interpreted as a measure of real-world correctness.

## Architecture

```text
User
  |
  v
React + Vite dashboard (Vercel)
  |
  | @gradio/client
  v
Hugging Face Space (Gradio API; public demo endpoint)
  |
  | loads model using a Space secret
  v
Private Hugging Face model repository
  |
  v
Multi-task DistilBERT inference
```

The browser connects directly to the Hugging Face Space through `@gradio/client`. The model weights are stored in a private Hugging Face repository and accessed by the Space using a server-side secret. Do not put Hugging Face tokens or other secrets in frontend source code.

The repository also contains a local FastAPI implementation under `src/api/`. That is a separate local-serving path; **the currently deployed dashboard uses the Gradio Space**, not the local FastAPI server.

## Evaluation: interpret with caution

The current model is not validated for production use. The V3 experiment used a combined training corpus containing provisional Banking77-to-project-intent mappings and first-pass TWCS pilot annotations. These are not adjudicated gold labels.

On the small source-specific TWCS validation subset of 28 first-pass annotated examples, the recorded V3 results were:

- **Intent:** accuracy 0.61; macro-F1 0.48.
- **Urgency:** accuracy 0.607; macro-F1 0.393 for the supported classes.
- **Critical urgency:** no training examples; it is not learned and is masked from prediction.
- **High urgency:** recall was 0.00 on the available validation examples.

The validation subset is very small and class-imbalanced. These figures are exploratory diagnostics only; they do not establish generalization to real customer-support traffic. The current data does not provide a sufficiently reliable gold evaluation set. Do not advertise these values as production accuracy or as an independently verified benchmark.

### Known data limitations

- Banking77 is a banking-domain dataset with 77 fine-grained intents. Its labels are coarsened into the project's four-intent taxonomy; it does not provide a complaint label or urgency labels.
- TWCS (Customer Support on Twitter) uses historical, platform-specific messages and first-pass pilot annotations. The pilot has unresolved context-dependent examples and limited class coverage.
- The current annotation pilot did not produce critical-urgency examples. Critical urgency cannot be learned or evaluated from the present data.
- Label agreement and class coverage are not yet adequate for gold-standard evaluation.
- PII masking is best-effort and is not guaranteed anonymization.

See [`docs/data_card.md`](docs/data_card.md), [`docs/annotation_guidelines.md`](docs/annotation_guidelines.md), and the experiment reports for dataset provenance and limitations.

## Repository layout

```text
configs/                 # Canonical taxonomy and source-label mapping
src/data/                # Dataset preparation, annotation validation and split tools
src/models/              # Baselines and multi-task DistilBERT implementation
src/serving/             # Model loading, prediction and human-review decision logic
src/api/                 # Local FastAPI inference API
frontend/                # React + Vite demo dashboard
docs/                    # Data card, annotation guidance, decisions and experiment docs
experiments/             # Experiment configuration and local training outputs (some files ignored)
tests/                   # Automated tests
```

Raw datasets, annotation exports, model checkpoints, tokens, and other private artifacts must remain outside Git unless their redistribution rights and privacy status have been explicitly reviewed.

## Run locally

### 1. Clone the repository

```powershell
git clone https://github.com/Harshit765G4/Customer-Support-Ticket-Intent-and-Urgency-Classifier.git
cd Customer-Support-Ticket-Intent-and-Urgency-Classifier
```

### 2. Set up Python

Python 3.11 is the recommended development version for this project.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Install the model-training dependencies separately when you intend to train or run the local DistilBERT service. Follow the instructions in `docs/MULTITASK_DISTILBERT_EXPERIMENT.md` and install a PyTorch build compatible with your system.

### 3. Run automated tests

From the repository root:

```powershell
python -m pytest
```

### 4. Run the frontend

```powershell
cd frontend
npm ci
npm run dev
```

Vite prints the local development URL in the terminal. The dashboard's default demo configuration connects to the hosted Hugging Face Space.

### 5. Build the frontend

```powershell
npm run build
```

### 6. Run the local FastAPI path (optional)

After installing the model/API dependencies and making the model checkpoint available locally:

```powershell
cd ..
python -m uvicorn src.api.app:app --host 127.0.0.1 --port 8000
```

The API exposes `/health`, `/metadata`, and `/predict`. The local FastAPI service defaults to the V3 experiment directory; configure `CUSTOMER_SUPPORT_MODEL_DIR` and `CUSTOMER_SUPPORT_DEVICE` when using a different checkpoint. This local path is not the endpoint currently used by the deployed dashboard.

## Data, licensing and privacy

- Banking77's upstream card identifies its dataset license as CC BY 4.0; verify the current upstream terms before redistribution or reuse.
- The TWCS Kaggle listing identifies CC BY-NC-SA 4.0 and asks users considering full-dataset/commercial use to contact the creator. The current model has been trained using TWCS-derived annotations. **Do not use or sell this model commercially until the relevant rights have been clarified or the model has been retrained on appropriately licensed data, with legal review.**
- Never commit raw datasets, annotation exports, customer tickets, credentials, API tokens, private model weights, or logs containing sensitive text.
- Do not treat PII masking as anonymization. Review any sample before sharing it.

This README is project documentation, not legal advice. Re-check upstream licenses and platform terms before each public or commercial release.

## Current product-readiness gaps

Before treating SupportIQ as a product, the project still needs:

1. A properly adjudicated, representative, legally usable gold dataset and a frozen held-out test set.
2. Better class balance and evidence for all four urgency classes, especially `high` and `critical`.
3. Source-specific evaluation, calibration, threshold selection, error analysis, and coverage-versus-risk reporting.
4. Authenticated API access, rate limiting, quotas, abuse protection, tenant isolation, and appropriate CORS configuration.
5. Privacy/retention controls, secure logging, deletion workflows, and a reviewed privacy notice and terms.
6. A persistent human-review workflow, audit trail, feedback capture, monitoring, and operational support.
7. Commercially suitable data/model rights and hosting arrangements; the current free demo infrastructure is for demonstration, not a service-level commitment.

Until these gaps are addressed, use SupportIQ only as an experimental portfolio/demo project with synthetic or non-sensitive sample tickets. Keep human review mandatory.

## Contributing and release hygiene

- Run tests and build checks before committing.
- Commit source code, tests, configuration, and documentation—not local datasets, model checkpoints, secrets, temporary deployment files, or backups.
- Use small, descriptive commits and review `git status` before staging.
- Record dataset revisions, experiment settings, model versions, and evaluation limitations so results can be reproduced.
