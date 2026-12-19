"""Deterministic CI guardrails: banned-word scan, pinned samples SHA-256 check, and secret scan."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

SKIP_DIRS = frozenset({
    ".git",
    ".venv",
    "venv",
    "node_modules",
    ".next",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    "target",
    "pgdata",
})

# Authoritative planning specs in docs/ define the policy rules themselves; pinned upstream
# COBOL sample files are unmodified third-party MIT sources verified separately by SHA-256.
BANNED_SCAN_EXEMPT_PREFIXES = (
    "samples/cobol-banking-masterclass/",
    "docs/CodeVouch_Project_Master_Plan.md",
    "docs/Playbook_",
    "eval/ci_checks.py",
    "claude-code-prompt.md",
)

TEXT_EXTENSIONS = frozenset({
    ".md",
    ".py",
    ".ts",
    ".tsx",
    ".js",
    ".jsx",
    ".html",
    ".css",
    ".json",
    ".yml",
    ".yaml",
    ".toml",
    ".sh",
    ".txt",
    ".ini",
    ".cfg",
})

# Built via concatenation so this file itself never contains raw prohibited tokens.
BANNED_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("cer" + "tif*", re.compile(r"\b" + "cer" + r"tif\w*", re.IGNORECASE)),
    ("gua" + "rantee*", re.compile(r"\b" + "gua" + r"rantee\w*", re.IGNORECASE)),
    ("pro" + "ven equivalent", re.compile(r"\b" + "pro" + r"ven\s+equivalent\b", re.IGNORECASE)),
    ("pro" + "ves equivalence", re.compile(r"\b" + "pro" + r"ves\s+equivalence\b", re.IGNORECASE)),
)

SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("Google API key", re.compile(r"AIza[0-9A-Za-z_-]{35}")),
    ("Private key block", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    ("GitHub token", re.compile(r"\bgh[pousr]_[A-Za-z0-9_]{36,}\b")),
    ("AWS access key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    (
        "Hardcoded GEMINI_API_KEY",
        re.compile(r"^[ \t]*GEMINI_API_KEY[ \t]*=[ \t]*(?!your_gemini_api_key_here[ \t]*$|\"\"$|''$)\S+", re.MULTILINE),
    ),
)

FORBIDDEN_SECRET_FILENAMES = frozenset({".env", ".env.local", ".env.production"})
FORBIDDEN_SECRET_SUFFIXES = frozenset({".pem", ".key"})


def _iter_repo_files(repo_root: Path) -> list[Path]:
    results: list[Path] = []
    for path in sorted(repo_root.rglob("*")):
        if not path.is_file():
            continue
        rel_parts = path.relative_to(repo_root).parts
        if any(part in SKIP_DIRS for part in rel_parts):
            continue
        results.append(path)
    return results


def sha256_lf(path: Path) -> str:
    """Compute cross-platform SHA-256 normalizing CRLF to LF."""
    normalized = path.read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(normalized).hexdigest()


def _tracked_files(repo_root: Path) -> set[str] | None:
    """Paths tracked by git, or None when the directory is not a git checkout."""
    if not (repo_root / ".git").exists():
        return None
    proc = subprocess.run(["git", "ls-files", "-z"], cwd=repo_root, capture_output=True, check=False)
    if proc.returncode != 0:
        return None
    return {name for name in proc.stdout.decode("utf-8").split("\0") if name}


def check_banned_words(repo_root: Path) -> list[str]:
    """Scan UI, README, code, and reports for prohibited over-claiming terms.

    In a git checkout only tracked files are scanned: private notes are not project claims.
    """
    findings: list[str] = []
    tracked = _tracked_files(repo_root)
    for path in _iter_repo_files(repo_root):
        rel = path.relative_to(repo_root).as_posix()
        if tracked is not None and rel not in tracked:
            continue
        if any(rel.startswith(prefix) for prefix in BANNED_SCAN_EXEMPT_PREFIXES):
            continue
        if path.suffix.lower() not in TEXT_EXTENSIONS:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for line_no, line in enumerate(text.splitlines(), start=1):
            for label, pattern in BANNED_PATTERNS:
                match = pattern.search(line)
                if match:
                    findings.append(f"{rel}:{line_no}: prohibited term matching '{label}' ('{match.group(0)}')")
    return findings


def check_samples_integrity(repo_root: Path, manifest_rel: str = "eval/samples_sha256.json") -> list[str]:
    """Verify pinned COBOL & copybook files under samples/cobol-banking-masterclass/ match SHA-256 manifest."""
    manifest_path = repo_root / manifest_rel
    if not manifest_path.exists():
        return [f"Missing SHA-256 manifest: {manifest_rel}"]

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    expected: dict[str, str] = manifest.get("files", {})
    findings: list[str] = []

    sample_dir = repo_root / "samples" / "cobol-banking-masterclass"
    if not sample_dir.exists():
        return ["Missing samples/cobol-banking-masterclass directory."]

    actual_files = {
        p.relative_to(repo_root).as_posix(): p
        for p in sorted(sample_dir.rglob("*"))
        if p.is_file()
    }

    for rel, exp_hash in sorted(expected.items()):
        if rel not in actual_files:
            findings.append(f"Missing pinned sample file: {rel}")
            continue
        actual_hash = sha256_lf(actual_files[rel])
        if actual_hash != exp_hash:
            findings.append(f"SHA-256 mismatch on pinned sample {rel}: expected {exp_hash}, got {actual_hash}")

    for rel in sorted(actual_files):
        if rel not in expected:
            findings.append(f"Unexpected unpinned file in samples/cobol-banking-masterclass/: {rel}")

    return findings


def check_secrets(repo_root: Path) -> list[str]:
    """Scan git-tracked (or standalone workspace) paths for leaked credentials or secret files."""
    findings: list[str] = []

    git_dir = repo_root / ".git"
    has_git = git_dir.exists()
    tracked_set: set[str] | None = None
    if has_git:
        proc = subprocess.run(
            ["git", "ls-files"],
            cwd=repo_root,
            capture_output=True,
            text=True,
            check=False,
        )
        tracked_set = {line.strip() for line in proc.stdout.splitlines() if line.strip()}
        for tracked in sorted(tracked_set):
            name = Path(tracked).name
            if name in FORBIDDEN_SECRET_FILENAMES or Path(tracked).suffix.lower() in FORBIDDEN_SECRET_SUFFIXES:
                findings.append(f"Forbidden secret file tracked in git: {tracked}")

    for path in _iter_repo_files(repo_root):
        rel = path.relative_to(repo_root).as_posix()
        is_secret_file = path.name in FORBIDDEN_SECRET_FILENAMES or path.suffix.lower() in FORBIDDEN_SECRET_SUFFIXES
        if is_secret_file:
            # In a git repo, untracked/gitignored local .env files are expected for dev setup;
            # only flag untracked secret files when scanning a standalone directory without .git.
            if not has_git:
                findings.append(f"Forbidden secret file present in workspace: {rel}")
            continue
        if has_git and tracked_set is not None and rel not in tracked_set:
            # Also check untracked files in git unless they are gitignored.
            chk = subprocess.run(
                ["git", "check-ignore", "-q", rel],
                cwd=repo_root,
                check=False,
            )
            if chk.returncode == 0:
                continue
        if (
            path.suffix.lower() not in TEXT_EXTENSIONS
            and path.name != ".env.example"
            and not path.name.startswith("Dockerfile")
        ):
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for label, pattern in SECRET_PATTERNS:
            for match in pattern.finditer(text):
                line_no = text.count("\n", 0, match.start()) + 1
                findings.append(f"{rel}:{line_no}: potential secret detected ({label})")

    return findings


def run_all_checks(repo_root: Path | None = None) -> int:
    root = (repo_root or Path(__file__).resolve().parents[1]).resolve()
    checks = (
        ("Banned-word policy check", check_banned_words(root)),
        ("Pinned samples SHA-256 check", check_samples_integrity(root)),
        ("Secret scan", check_secrets(root)),
    )
    failed = False
    for title, errors in checks:
        if errors:
            failed = True
            print(f"[FAIL] {title}:")
            for err in errors:
                print(f"  - {err}")
        else:
            print(f"[PASS] {title}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(run_all_checks())
