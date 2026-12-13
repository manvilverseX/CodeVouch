"""Export or check drift on CodeVouch's committed docs/openapi.json schema."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from backend.core.app import app

REPO_ROOT = Path(__file__).resolve().parents[2]
OPENAPI_PATH = REPO_ROOT / "docs" / "openapi.json"


def render_openapi() -> str:
    """Serialize the live FastAPI OpenAPI schema identically to docs/openapi.json."""
    return json.dumps(app.openapi(), indent=2) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Export or verify docs/openapi.json against FastAPI app")
    parser.add_argument("--check", action="store_true", help="Exit non-zero if docs/openapi.json has drifted")
    parser.add_argument("--out", type=Path, default=OPENAPI_PATH, help="Target OpenAPI JSON path")
    args = parser.parse_args(argv)

    expected = render_openapi()
    target = Path(args.out)

    if args.check:
        if not target.is_file():
            print(f"OpenAPI snapshot missing: {target}", file=sys.stderr)
            return 1
        actual = target.read_text(encoding="utf-8")
        if actual != expected:
            print(f"OpenAPI schema drift detected in {target}; run python -m backend.core.export_openapi", file=sys.stderr)
            return 1
        print(f"OpenAPI schema matches {target}.")
        return 0

    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(expected, encoding="utf-8", newline="\n")
    print(f"Exported OpenAPI schema to {target}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
