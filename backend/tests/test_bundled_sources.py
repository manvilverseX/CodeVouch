"""The COBOL shown in the UI must match the pinned files, or line links would point at the wrong code."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SAMPLES = ROOT / "samples" / "cobol-banking-masterclass"
BUNDLE = ROOT / "frontend" / "src" / "data" / "cobol-samples.ts"


def test_bundled_sources_match_the_pinned_files_line_by_line() -> None:
    ts = BUNDLE.read_text(encoding="utf-8")
    entries = re.findall(r"filename: '([^']+)',.*?source: `((?:\\.|[^`\\])*)`", ts, re.DOTALL)
    assert {"VALENGN.cbl", "INTCALC.cbl"} <= {name for name, _ in entries}
    for name, raw in entries:
        shown = re.sub(r"\\([`$\\])", r"\1", raw).splitlines()
        pinned = next(SAMPLES.rglob(name)).read_text(encoding="utf-8").splitlines()
        assert [line.rstrip() for line in shown] == [line.rstrip() for line in pinned], name