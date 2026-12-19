# Getting Started

This guide covers all three operating modes of CodeVouch on Windows PowerShell (with POSIX notes where they differ).

## Prerequisites

| Mode | Required Tools | Cost |
| :--- | :--- | :--- |
| **Mode A (Offline)** | Python 3.11+ | Free |
| **Mode B (Docker Sandbox)** | Docker Desktop + prebuilt `sandbox-cobol` & `sandbox-java` images (no host compilers needed) | Free |
| **Mode C (AI-Assisted)** | Optional Gemini, OpenAI, or Anthropic API key | Billed by provider |

## Install From Local Source (Mode A)

> `codevouch` is not yet published on PyPI. Install directly from a local clone.

```powershell
git clone https://github.com/manvilverseX/CodeVouch.git
cd CodeVouch
python -m venv .venv
.\.venv\Scripts\Activate.ps1   # macOS/Linux: source .venv/bin/activate
pip install -e .
```

## First Offline Verification

```powershell
codevouch doctor
codevouch verify --config examples/rounding-half-up-vs-bankers/codevouch.yaml
codevouch verify --config examples/rounding-half-up-vs-bankers/codevouch-buggy.yaml --format html --output rounding.html
```

- Passing example exits `0` (`PASS: 3/3 evaluated test cases agreed (100.00%)`).
- Buggy banker's rounding example exits `1` (`FAIL: 1/3 evaluated test cases agreed (33.33%)`), catching `0.01` vs `0.00` on `ROUND-001` and `0.03` vs `0.02` on `ROUND-003`.

## Replay Historical Benchmark

```powershell
codevouch benchmark --replay --runs-dir reports/runs/final_remediation
```

## Run Full Stack (Mode B + Web UI)

```powershell
cp .env.example .env
docker compose up --build -d --wait
```

Open `http://localhost:3000`. Leave `GEMINI_API_KEY` blank to browse saved runs without incurring API charges.
