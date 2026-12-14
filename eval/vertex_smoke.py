"""Guarded Vertex AI smoke check (dry-run by default; --confirm-paid for 1 small call)."""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from backend.core.gemini_client import DEFAULT_MODEL, GeminiClient

REPO_ROOT = Path(__file__).resolve().parents[1]


def _load_dotenv_if_present(env_path: Path) -> None:
    if not env_path.is_file():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        k, v = stripped.split("=", 1)
        k = k.strip()
        v = v.strip().strip('"').strip("'")
        if k and k not in os.environ and v:
            os.environ[k] = v


def main() -> int:
    parser = argparse.ArgumentParser(description="Check Vertex AI configuration or run 1 small smoke call.")
    parser.add_argument("--confirm-paid", action="store_true", help="Actually send 1 small paid Vertex AI request.")
    args = parser.parse_args()

    _load_dotenv_if_present(REPO_ROOT / ".env")
    project = os.getenv("VERTEX_PROJECT_ID", "").strip()
    location = os.getenv("VERTEX_LOCATION", "asia-south1").strip() or "asia-south1"
    model = os.getenv("GEMINI_MODEL_STAGE1", DEFAULT_MODEL).strip() or DEFAULT_MODEL

    print(f"Vertex AI config: project_set={bool(project)}, location={location}, model={model}")
    if not args.confirm_paid:
        print("Dry-run only (no paid call). Pass --confirm-paid to test live Vertex AI.")
        return 0

    if not project:
        print("ERROR: VERTEX_PROJECT_ID is not set in environment or .env.")
        return 1

    os.environ["GEMINI_PROVIDER"] = "vertex_ai"
    client = GeminiClient()
    res = client.generate(run_id="vertex-smoke", feature="stage1", prompt="Reply with OK.")
    print(f"region={location} requested={res.model} served={res.ledger_entry.served_model or res.model}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
