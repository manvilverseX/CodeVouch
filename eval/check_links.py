"""Offline checker for relative markdown links across CodeVouch public documentation."""

from __future__ import annotations

from pathlib import Path
import re
import sys

LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)#\s]+)(?:#[^)]*)?\)")
EXTERNAL_PREFIXES = ("http://", "https://", "mailto:", "file://", "tel:")


def iter_doc_files(repo_root: Path) -> list[Path]:
    files: list[Path] = []
    for name in (
        "README.md",
        "AGENTS.md",
        "CONTRIBUTING.md",
        "CODE_OF_CONDUCT.md",
        "SECURITY.md",
        "CHANGELOG.md",
        "ROADMAP.md",
        "SUPPORT.md",
    ):
        p = repo_root / name
        if p.is_file():
            files.append(p)
    for folder in ("docs", "examples"):
        base = repo_root / folder
        if base.is_dir():
            files.extend(sorted(base.rglob("*.md")))
    return files


def check_links(repo_root: Path) -> list[str]:
    broken: list[str] = []
    for doc in iter_doc_files(repo_root):
        text = doc.read_text(encoding="utf-8", errors="ignore")
        in_fence = False
        for line_no, line in enumerate(text.splitlines(), start=1):
            if line.strip().startswith("```"):
                in_fence = not in_fence
                continue
            if in_fence:
                continue
            for match in LINK_RE.finditer(line):
                target = match.group(1).strip()
                if not target or target.startswith(EXTERNAL_PREFIXES) or target.startswith("#"):
                    continue
                resolved = (doc.parent / target).resolve()
                if not resolved.exists():
                    rel_doc = doc.relative_to(repo_root).as_posix()
                    broken.append(f"{rel_doc}:{line_no} -> missing link target '{target}'")
    return broken


def main() -> int:
    repo_root = Path(__file__).resolve().parents[1]
    broken = check_links(repo_root)
    if broken:
        print(f"[FAIL] Broken documentation links ({len(broken)}):")
        for item in broken:
            print(f"  - {item}")
        return 1
    print(f"[PASS] Documentation relative links check ({len(iter_doc_files(repo_root))} files)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
