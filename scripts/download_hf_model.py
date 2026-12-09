"""Download and validate the private SupportIQ model checkpoint at startup.

Required environment variables:
  HF_MODEL_REPO: Hugging Face model repo, e.g. HeyNerd04/supportiq-distilbert-v3
  HF_TOKEN: fine-grained read token for that private model repo (needed only
            when the model is not already complete on the persistent disk)

Optional environment variables:
  HF_MODEL_REVISION: branch, tag, or commit SHA (defaults to main)
  CUSTOMER_SUPPORT_MODEL_DIR: target directory for the model files
  HF_MODEL_DOWNLOAD_WORKERS: parallel download workers (defaults to 4)
"""
from __future__ import annotations

import os
from pathlib import Path

from huggingface_hub import snapshot_download

DEFAULT_REPO = "HeyNerd04/supportiq-distilbert-v3"
DEFAULT_MODEL_DIR = ".cache/models/multitask_distilbert_v3"

REQUIRED_FILES = (
    "multitask_model.pt",
    "labels.json",
    "training_summary.json",
    "tokenizer.json",
    "tokenizer_config.json",
    "special_tokens_map.json",
    "vocab.txt",
    "encoder/config.json",
    "encoder/model.safetensors",
)


def missing_model_files(model_dir: Path) -> list[str]:
    """Return required checkpoint-relative paths that are absent."""
    return [name for name in REQUIRED_FILES if not (model_dir / name).is_file()]


def directory_size_bytes(model_dir: Path) -> int:
    """Return the total size of files in the model directory."""
    return sum(path.stat().st_size for path in model_dir.rglob("*") if path.is_file())


def main() -> None:
    repo_id = os.getenv("HF_MODEL_REPO", DEFAULT_REPO).strip()
    revision = os.getenv("HF_MODEL_REVISION", "main").strip()
    model_dir = Path(
        os.getenv("CUSTOMER_SUPPORT_MODEL_DIR", DEFAULT_MODEL_DIR)
    ).expanduser()

    if not repo_id or "/" not in repo_id:
        raise SystemExit("HF_MODEL_REPO must be a Hugging Face repo in 'owner/name' form")
    if not revision:
        raise SystemExit("HF_MODEL_REVISION must not be empty")

    model_dir.mkdir(parents=True, exist_ok=True)
    missing = missing_model_files(model_dir)

    if missing:
        token = os.getenv("HF_TOKEN", "").strip()
        if not token:
            raise SystemExit(
                "HF_TOKEN is required because the model is private and the local model directory is incomplete"
            )

        workers_raw = os.getenv("HF_MODEL_DOWNLOAD_WORKERS", "4")
        try:
            workers = max(1, min(8, int(workers_raw)))
        except ValueError as exc:
            raise SystemExit("HF_MODEL_DOWNLOAD_WORKERS must be an integer from 1 to 8") from exc

        print(
            f"Downloading private model {repo_id}@{revision} to {model_dir} ...",
            flush=True,
        )
        snapshot_download(
            repo_id=repo_id,
            repo_type="model",
            revision=revision,
            token=token,
            local_dir=str(model_dir),
            max_workers=workers,
        )
    else:
        print(f"Complete model already present at {model_dir}; download skipped.", flush=True)

    missing = missing_model_files(model_dir)
    if missing:
        raise SystemExit(
            "Model download finished but required files are missing: " + ", ".join(missing)
        )

    size_mb = directory_size_bytes(model_dir) / (1024 * 1024)
    print(
        f"Model checkpoint ready: repo={repo_id}, revision={revision}, "
        f"directory={model_dir}, size={size_mb:.2f} MiB",
        flush=True,
    )


if __name__ == "__main__":
    main()
