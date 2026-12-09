# SupportIQ FastAPI deployment on Render

This patch deploys the existing FastAPI application and its V3 DistilBERT checkpoint. The model stays in a private Hugging Face repository; no model weights or source datasets are added to Git.

## Files in this patch

- `.python-version`: selects Python 3.11.11 rather than Render's newer default.
- `requirements-render.txt`: minimal backend dependencies. PyTorch is installed separately as a CPU wheel.
- `scripts/download_hf_model.py`: downloads the private model into the persistent disk and validates all files required by `DistilBERTTicketPredictor`.
- `render.yaml`: Render Blueprint for a Singapore-region Standard web service with a 2 GB persistent disk.

## Apply the patch

Copy the files/folders into the repository root, preserving the paths. Do not overwrite existing project source files.

From the repository root, run:

```powershell
python -m py_compile .\scripts\download_hf_model.py
python -m pip check
```

## Hugging Face secret

Create a separate Fine-grained Hugging Face token with **Read** access only to `HeyNerd04/supportiq-distilbert-v3`. Do not use the upload/write token on Render. Set the read token as the Render secret `HF_TOKEN`; never put it in Git or `render.yaml`.

## Render Blueprint

1. Push the deployment files to the GitHub `main` branch.
2. In Render, choose **New > Blueprint**, connect `Harshit765G4/Customer-Support-Ticket-Intent-and-Urgency-Classifier`, and select `main`.
3. Review the proposed service before applying it. It creates a paid Standard web service in Singapore and a 2 GB persistent disk.
4. Supply the `HF_TOKEN` value when Render prompts for it. If the service is created manually instead of through a Blueprint, add the same environment variables listed in `render.yaml`.
5. Confirm the service settings: `healthCheckPath=/health`, build command and start command from `render.yaml`.

## Cost and capacity

The current Render pricing page lists the Standard web service (1 CPU / 2 GB RAM) at US$25/month. Persistent SSD storage is listed at US$0.25/GB/month; the configured 2 GB disk is therefore approximately US$0.50/month. Check the current Render pricing page before confirming. The 512 MB Free tier is not appropriate for this PyTorch model. The 2 GB tier is a starting point, not a capacity guarantee; monitor memory during model loading and inference. If the service is terminated for memory use, scale to 4 GB or optimize/quantize the model.

## Runtime behavior

- The start command downloads the private checkpoint to `/var/data/models/multitask_distilbert_v3` if required files are missing.
- The persistent disk keeps the model across deploys and restarts.
- FastAPI loads the model lazily on the first `/predict` request.
- `/health` confirms that the API process responds. `/metadata` reports whether the model has loaded.
- CPU inference is selected with `CUSTOMER_SUPPORT_DEVICE=cpu`.
- CORS permits only `https://supportiq-steel.vercel.app` by default.

## After Render is live

1. Test `https://<render-service>.onrender.com/health`.
2. Test `/metadata`; before the first prediction, `model_loaded` may be `false` because model loading is lazy.
3. Submit a synthetic sample ticket from the Vercel dashboard. Confirm that `/predict` succeeds and `review_required` remains `true`.
4. In Vercel, set `VITE_API_BASE_URL` to the Render base URL and redeploy the frontend.

CORS is not authentication. The API is internet-accessible and currently has no user authentication or rate limit. Treat this as an experimental public demo only, use synthetic tickets, and add server-side access controls/rate limiting before accepting real customer tickets or promoting the service for production use.
