import json
import socket

from eval.run_benchmark import main, render, summarize


def _run(run_id, arm, status, tokens, cost):
    return {
        "run_id": run_id, "arm": arm, "module": "INTCALC", "status": status,
        "prompt_tokens": tokens, "completion_tokens": tokens * 2, "cost_usd": cost,
        "wall_time_ms": tokens * 10, "retry_count": 0,
    }


def _write(path, *records):
    path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")


def _fixture(tmp_path):
    _write(
        tmp_path / "a.jsonl",
        _run("a", "B0", "passed", 10, "0.000001"),
        _run("b", "B0", "compile_failed", 30, "0.000003"),
        _run("c", "B0", "passed", 20, "0.000008"),
    )
    _write(tmp_path / "m.jsonl", {
        "kind": "mutation", "run_id": "m1", "module": "INTCALC",
        "cobol": {"killed": 3, "tested": 4, "invalid": 1, "kill_rate": "0.7500", "mutants": []},
        "java": {"killed": 1, "tested": 2, "kill_rate": "0.5000"},
    })


def test_summarize_reports_median_min_max_and_all_failures(tmp_path):
    _fixture(tmp_path)
    summary = summarize(tmp_path)
    row = summary["runs"]["B0 INTCALC"]
    assert (row["runs"], row["passed"]) == (3, 2)
    assert row["prompt_tokens"] == {"median": "20", "min": "10", "max": "30"}
    assert row["cost_usd"] == {"median": "0.000003", "min": "0.000001", "max": "0.000008"}
    assert summary["failures"] == [{"run_id": "b", "arm": "B0", "module": "INTCALC", "status": "compile_failed"}]
    assert summary["mutation"][0]["cobol"]["kill_rate"] == "0.7500"
    text = render(summary)
    for needle in ("B0 INTCALC", "compile_failed", "0.7500", "0.5000", "0.000008"):
        assert needle in text


def test_replay_uses_no_network_and_no_key(tmp_path, monkeypatch, capsys):
    _fixture(tmp_path)

    def _blocked(*args, **kwargs):
        raise AssertionError("replay must not open sockets")

    monkeypatch.setattr(socket, "socket", _blocked)
    monkeypatch.setattr(socket, "create_connection", _blocked)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert main(["--replay", "--runs-dir", str(tmp_path)]) == 0
    assert "0.7500" in capsys.readouterr().out


def test_replay_with_no_artifacts_fails(tmp_path):
    assert main(["--replay", "--runs-dir", str(tmp_path)]) == 1


def test_live_runs_each_arm_n_times(tmp_path, monkeypatch):
    import eval.baselines as b

    monkeypatch.setattr(b, "default_gemini_caller", lambda: lambda *a: b.LLMResult("class X {}", "m", 1, 1))
    monkeypatch.setattr(b, "default_sandbox_java_caller", lambda: lambda *a: b.SandboxResult(ok=True, stage="ok"))
    assert main(["--live", "--run-id", "t", "--runs", "2", "--runs-dir", str(tmp_path)]) == 0
    assert sorted(p.name for p in tmp_path.glob("*.jsonl")) == [
        "t-B0-1.jsonl", "t-B0-2.jsonl", "t-B1-1.jsonl", "t-B1-2.jsonl",
    ]
