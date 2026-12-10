import base64
from types import SimpleNamespace

from backend.core.contracts import SandboxStatus
from backend.core.gemini_client import GeminiClient
from eval.baselines import LLMResult, SandboxResult, run_baseline

JAVA = (
    "package com.codevouch.gen.valengn; import java.math.BigDecimal; import java.time.Clock;\n"
    "public class ValengnTranslation { public static void main(String[] args) {} }"
)


def _case(case_id, split):
    return {
        "case_id": case_id, "module": "VALENGN", "split": split, "as_of_date": "20260329",
        "origin": "manual", "inputs": {"function_code": "VDAT", "input_data": "20240229".ljust(80)},
    }


CASES = [_case("VALENGN-0001", "repair"), _case("VALENGN-0007", "heldout"), _case("VALENGN-0009", "heldout")]


class FakeSandbox:
    """COBOL always prints OK; Java prints OK except on the cases listed in wrong."""

    def __init__(self, wrong=()):
        self.wrong = set(wrong)
        self.java_cases = []

    def _resp(self, text):
        out = base64.b64encode(text.encode()).decode()
        return SimpleNamespace(status=SandboxStatus.OK, exit_code=0, outputs={"stdout": out})

    def run_cobol(self, req):
        return self._resp("OK")

    def run_java(self, req):
        raw = req.workdir_files.get("case.json")
        case_json = base64.b64decode(raw).decode() if raw else ""
        self.java_cases.append(case_json)
        return self._resp("NO" if any(c in case_json for c in self.wrong) else "OK")


def test_heldout_cases_never_reach_the_arm_and_only_score_the_result(tmp_path):
    seen = []

    def sandbox_fn(_module, _java, case):
        seen.append(case["case_id"])
        return SandboxResult(ok=True, stage="ok")

    manifest = run_baseline(
        arm="B1", module="VALENGN", run_id="s1", cases=CASES, runs_dir=tmp_path,
        llm_fn=lambda *a: LLMResult(JAVA, "gemini-2.5-flash", 10, 20),
        sandbox_fn=sandbox_fn, sandbox_client=FakeSandbox(wrong={"VALENGN-0009"}),
    )
    assert seen == ["VALENGN-0001"]
    assert manifest["heldout"] == [
        {"case_id": "VALENGN-0007", "verdict": "match"},
        {"case_id": "VALENGN-0009", "verdict": "mismatch", "mismatched_records": [1], "fields": ["line"]},
    ]
    assert (manifest["heldout_total"], manifest["heldout_matched"]) == (2, 1)
    assert manifest["generation"] == {"temperature": "0.0", "seed": 42}


def test_no_runnable_java_counts_every_heldout_case_as_failed(tmp_path):
    manifest = run_baseline(
        arm="B0", module="VALENGN", run_id="s2", cases=CASES, runs_dir=tmp_path,
        llm_fn=lambda *a: LLMResult("bad", "gemini-2.5-flash", 1, 1),
        sandbox_fn=lambda *a: SandboxResult(ok=False, stage="compile", stderr="boom", exit_code=1),
    )
    assert manifest["status"] == "compile_failed"
    assert [h["verdict"] for h in manifest["heldout"]] == ["candidate_error", "candidate_error"]


def test_intcalc_heldout_scoring_uses_the_shared_loader_and_out_dir():
    from eval.pipeline_arm import score_heldout

    report = base64.b64encode(b" BNKA000100000013 SV  $10.00\n").decode()

    class Recorder:
        def __init__(self):
            self.cobol, self.java = [], []

        def run_cobol(self, req):
            self.cobol.append(req)
            return SimpleNamespace(status=SandboxStatus.OK, exit_code=0, outputs={"INTEREST.RPT": report})

        def run_java(self, req):
            self.java.append(req)
            return SimpleNamespace(status=SandboxStatus.OK, exit_code=0, outputs={"out/INTEREST.RPT": report})

    case = {
        "case_id": "INTCALC-0010", "module": "INTCALC", "split": "heldout", "as_of_date": "20260302",
        "origin": "manual",
        "inputs": {"accounts": [{
            "ACCT-NUMBER": "BNKA000100000013", "ACCT-TYPE": "SV", "ACCT-STATUS": "A",
            "ACCT-CURRENT-BAL": "10000.00", "ACCT-INTEREST-RATE": "0.040000",
            "ACCT-OPEN-DATE": "20260101", "ACCT-LAST-STMT-DATE": "00000000",
        }]},
    }
    client = Recorder()
    assert score_heldout("INTCALC", "class X {}", [case], client) == [{"case_id": "INTCALC-0010", "verdict": "match"}]
    assert client.cobol[0].entrypoint == "INTCALC_LOADER.cbl"
    assert client.java[0].args == ["case.json", "out"] and "out/.keep" in client.java[0].workdir_files


def test_b2_repairs_on_repair_cases_only_and_counts_every_llm_call(tmp_path):
    calls = []

    def sdk(_model, prompt, _temperature, _seed):
        calls.append(prompt)
        if len(calls) == 1:  # Stage 1 rule extraction
            return "[]", 100, 10
        return JAVA, 100, 10

    sandbox = FakeSandbox(wrong={"VALENGN-0001"})  # never matches, so the bounded repair loop exhausts
    manifest = run_baseline(
        arm="B2", module="VALENGN", run_id="s3", cases=CASES, runs_dir=tmp_path,
        gemini_client=GeminiClient(sdk_caller=sdk), sandbox_client=sandbox,
    )
    assert manifest["repair_status"] == "escalated"
    assert manifest["retry_count"] == 3
    assert (manifest["prompt_tokens"], manifest["completion_tokens"]) == (500, 50)  # rules + translate + 3 repairs
    assert [h["verdict"] for h in manifest["heldout"]] == ["match", "match"]
    assert all("VALENGN-0007" not in c for c in sandbox.java_cases[:-2])  # held-out only in the final scoring
