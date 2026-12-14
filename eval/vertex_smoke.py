"""Guarded Vertex AI smoke check (dry-run by default; --confirm-paid for 1 small call)."""

from __future__ import annotations

import argparse
import os

from backend.core.gemini_client import DEFAULT_MODEL, GeminiClient


def main() -> int:
    parser = argparse.ArgumentParser(description="Check Vertex AI configuration or run 1 small smoke call.")
    parser.add_argument("--confirm-paid", action="store_true", help="Actually send 1 small paid Vertex AI request.")
    args = parser.parse_args()

    project = os.getenv("VERTEX_PROJECT_ID", "").strip()
    location = os.getenv("VERTEX_LOCATION", "asia-south1").strip() or "asia-south1"
    model = os.getenv("GEMINI_MODEL_STAGE1", DEFAULT_MODEL).strip() or DEFAULT_MODEL

    print(f"Vertex AI config: project_set={bool(project)}, location={location}, model={model}")
    if not args.confirm_paid:
        print("Dry-run only (no paid call). Pass --confirm-paid with GEMINI_PROVIDER=vertex_ai to test live.")
        return 0

    if not project:
        print("ERROR: VERTEX_PROJECT_ID is not set.")
        return 1

    os.environ["GEMINI_PROVIDER"] = "vertex_ai"
    client = GeminiClient()
    res = client.generate(run_id="vertex-smoke", feature="stage1", prompt="Reply with OK.")
    print(f"region={location} requested={res.model} served={res.ledger_entry.served_model or res.model}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
