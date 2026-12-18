"""Safe JSON, Markdown, and standalone HTML verification report renderers."""

from __future__ import annotations

import html
import json

from codevouch.exceptions import ConfigurationError
from codevouch.models import VerificationResult


def render_json(result: VerificationResult) -> str:
    return json.dumps(result.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n"


def render_text(result: VerificationResult) -> str:
    s = result.summary
    lines = [
        f"CodeVouch Verification Report ({result.name})",
        f"Engine: {result.engine_version} | Mode: {result.mode} | Policy: {result.policy.name} (v{result.policy.version})",
        f"Languages: {result.original_language} -> {result.translated_language}",
        f"Timestamp: {result.timestamp}",
        f"Verdict: {s.verdict} ({s.matched}/{s.total_cases} matched, {s.agreement_pct:.2f}% agreement, exit={s.exit_code})",
        "",
    ]
    for case in result.cases:
        lines.append(f"[{case.status.value}] {case.case_id} ({case.duration_ms} ms)")
        if case.error_message:
            lines.append(f"    error: {case.error_message}")
        for diff in case.differences:
            lines.append(
                f"    - {diff.status.value} rec={diff.record} field={diff.field}: "
                f"expected={diff.expected!r} actual={diff.actual!r}"
                + (f" ({diff.note})" if diff.note else "")
            )
    if result.limitations:
        lines.append("")
        lines.append("Limitations:")
        for lim in result.limitations:
            lines.append(f"  - {lim}")
    return "\n".join(lines) + "\n"


def render_markdown(result: VerificationResult) -> str:
    s = result.summary
    lines = [
        f"# CodeVouch Verification Report — {result.name}",
        "",
        f"- **Verdict:** `{s.verdict}` ({s.matched}/{s.total_cases} cases agreed, `{s.agreement_pct:.2f}%`)",
        f"- **Mode:** `{result.mode}`",
        f"- **Languages:** `{result.original_language}` → `{result.translated_language}`",
        f"- **Policy:** `{result.policy.name}` (v{result.policy.version}, numeric=`{result.policy.numeric_mode.value}`, whitespace=`{result.policy.whitespace.value}`, percent=`{result.policy.percent_symbol.value}`)",
        f"- **Engine Version:** `{result.engine_version}`",
        f"- **Timestamp:** `{result.timestamp}`",
        "",
        "## Summary Metrics",
        "",
        "| Metric | Count |",
        "| :--- | ---: |",
        f"| Total cases | {s.total_cases} |",
        f"| Matched | {s.matched} |",
        f"| Value mismatches | {s.value_mismatches} |",
        f"| Missing fields | {s.missing_fields} |",
        f"| Extra fields | {s.extra_fields} |",
        f"| Format mismatches | {s.format_mismatches} |",
        f"| Compilation errors | {s.compilation_errors} |",
        f"| Execution errors | {s.execution_errors} |",
        f"| Timeouts | {s.timeouts} |",
        f"| Unsupported | {s.unsupported} |",
        f"| Inconclusive | {s.inconclusive} |",
        "",
        "## Case Results",
        "",
        "| Case ID | Status | Duration (ms) | Differences |",
        "| :--- | :--- | ---: | :--- |",
    ]
    for case in result.cases:
        if case.error_message:
            detail = case.error_message.replace("|", "\\|").replace("\n", " ")
        elif case.differences:
            detail = "; ".join(
                f"`{d.field}` ({d.status.value}: `{d.expected}` vs `{d.actual}`)"
                for d in case.differences[:5]
            ).replace("|", "\\|")
            if len(case.differences) > 5:
                detail += f" (+{len(case.differences) - 5} more)"
        else:
            detail = "—"
        lines.append(f"| `{case.case_id}` | `{case.status.value}` | {case.duration_ms} | {detail} |")

    if result.source_hashes or result.input_hashes:
        lines.extend(["", "## Integrity Hashes (SHA-256)", ""])
        for label, h in sorted(result.source_hashes.items()):
            lines.append(f"- source `{label}`: `{h}`")
        for label, h in sorted(result.input_hashes.items()):
            lines.append(f"- input `{label}`: `{h}`")

    if result.limitations:
        lines.extend(["", "## Limitations", ""])
        for lim in result.limitations:
            lines.append(f"- {lim}")
    return "\n".join(lines) + "\n"


def render_html(result: VerificationResult) -> str:
    """Render a self-contained HTML report with strict escaping for all dynamic text."""
    esc = html.escape
    s = result.summary
    badge_cls = {
        "PASS": "pass",
        "FAIL": "fail",
        "ERROR": "err",
        "UNSUPPORTED": "warn",
        "INCONCLUSIVE": "warn",
    }.get(s.verdict, "warn")

    rows: list[str] = []
    for case in result.cases:
        diff_html: list[str] = []
        if case.error_message:
            diff_html.append(f"<div class='note'>{esc(case.error_message)}</div>")
        for d in case.differences:
            ref = ""
            if d.original_source:
                loc = f"{d.original_source.file}:{d.original_source.line}" if d.original_source.line else d.original_source.file
                ref = f" <span class='ref'>[{esc(loc)} · {esc(d.original_source.basis)}]</span>"
            diff_html.append(
                f"<li><strong>{esc(d.status.value)}</strong> "
                f"<code>{esc(d.field)}</code> (rec {d.record}): "
                f"expected <code>{esc(d.expected)}</code>, actual <code>{esc(d.actual)}</code>"
                f"{ref}"
                + (f" — {esc(d.note)}" if d.note else "")
                + "</li>"
            )
        detail = f"<ul>{''.join(diff_html)}</ul>" if diff_html else "—"
        rows.append(
            f"<tr><td><code>{esc(case.case_id)}</code></td>"
            f"<td><span class='chip {esc(case.status.value.lower())}'>{esc(case.status.value)}</span></td>"
            f"<td class='num'>{case.duration_ms}</td>"
            f"<td>{detail}</td></tr>"
        )

    hash_items = [
        f"<li><code>{esc(k)}</code>: <code>{esc(v)}</code></li>"
        for k, v in sorted({**{f"source:{k}": v for k, v in result.source_hashes.items()}, **{f"input:{k}": v for k, v in result.input_hashes.items()}}.items())
    ]
    lim_items = [f"<li>{esc(lim)}</li>" for lim in result.limitations]

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>CodeVouch Report — {esc(result.name)}</title>
<style>
  body {{ font-family: system-ui, -apple-system, Segoe UI, sans-serif; color: #16181d; background: #f7f8fa; margin: 0; padding: 24px; line-height: 1.5; }}
  .wrap {{ max-width: 1080px; margin: 0 auto; background: #fff; border: 1px solid #d9dde3; border-radius: 10px; padding: 28px; }}
  h1 {{ margin: 0 0 8px; font-size: 1.5rem; }}
  h2 {{ margin: 24px 0 10px; font-size: 1.1rem; border-bottom: 1px solid #e5e7eb; padding-bottom: 6px; }}
  .meta {{ color: #4b5563; font-size: 0.92rem; margin-bottom: 16px; }}
  .badge {{ display: inline-block; padding: 3px 10px; border-radius: 999px; font-weight: 600; font-size: 0.85rem; }}
  .badge.pass {{ background: #dcfce7; color: #166534; }}
  .badge.fail {{ background: #fee2e2; color: #991b1b; }}
  .badge.err {{ background: #fef3c7; color: #92400e; }}
  .badge.warn {{ background: #e5e7eb; color: #374151; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 10px; margin: 16px 0; }}
  .card {{ background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 10px 12px; }}
  .card .k {{ font-size: 0.78rem; color: #64748b; text-transform: uppercase; }}
  .card .v {{ font-size: 1.25rem; font-weight: 700; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 0.9rem; }}
  th, td {{ border-bottom: 1px solid #e5e7eb; text-align: left; padding: 8px 10px; vertical-align: top; }}
  th {{ background: #f8fafc; font-weight: 600; }}
  .num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  code {{ font-family: ui-monospace, SFMono-Regular, Consolas, monospace; font-size: 0.86em; background: #f1f5f9; padding: 1px 4px; border-radius: 4px; }}
  ul {{ margin: 0; padding-left: 18px; }}
  .chip {{ font-size: 0.78rem; padding: 2px 6px; border-radius: 4px; background: #e5e7eb; }}
  .chip.match {{ background: #dcfce7; color: #166534; }}
  .chip.value_mismatch, .chip.missing_field, .chip.extra_field, .chip.format_mismatch {{ background: #fee2e2; color: #991b1b; }}
  .ref {{ color: #475569; font-size: 0.82em; }}
  .note {{ color: #991b1b; }}
</style>
</head>
<body>
<div class="wrap">
  <h1>CodeVouch Verification Report — {esc(result.name)} <span class="badge {badge_cls}">{esc(s.verdict)}</span></h1>
  <div class="meta">
    Engine <code>{esc(result.engine_version)}</code> · Mode <code>{esc(result.mode)}</code> ·
    <code>{esc(result.original_language)}</code> → <code>{esc(result.translated_language)}</code> ·
    Policy <code>{esc(result.policy.name)}</code> (v{esc(result.policy.version)}, numeric=<code>{esc(result.policy.numeric_mode.value)}</code>,
    whitespace=<code>{esc(result.policy.whitespace.value)}</code>, percent=<code>{esc(result.policy.percent_symbol.value)}</code>) ·
    {esc(result.timestamp)}
  </div>
  <div class="grid">
    <div class="card"><div class="k">Total</div><div class="v">{s.total_cases}</div></div>
    <div class="card"><div class="k">Matched</div><div class="v">{s.matched}</div></div>
    <div class="card"><div class="k">Agreement</div><div class="v">{s.agreement_pct:.2f}%</div></div>
    <div class="card"><div class="k">Value Diff</div><div class="v">{s.value_mismatches}</div></div>
    <div class="card"><div class="k">Format Diff</div><div class="v">{s.format_mismatches}</div></div>
    <div class="card"><div class="k">Missing/Extra</div><div class="v">{s.missing_fields + s.extra_fields}</div></div>
    <div class="card"><div class="k">Errors</div><div class="v">{s.compilation_errors + s.execution_errors + s.timeouts}</div></div>
  </div>
  <h2>Case Results</h2>
  <table>
    <thead><tr><th>Case ID</th><th>Status</th><th class="num">Duration (ms)</th><th>Differences</th></tr></thead>
    <tbody>{"".join(rows) if rows else "<tr><td colspan='4'>No cases evaluated.</td></tr>"}</tbody>
  </table>
  <h2>Integrity Hashes (SHA-256)</h2>
  <ul>{"".join(hash_items) if hash_items else "<li>None recorded.</li>"}</ul>
  <h2>Limitations</h2>
  <ul>{"".join(lim_items)}</ul>
</div>
</body>
</html>
"""


def render_report(result: VerificationResult, fmt: str = "json") -> str:
    key = fmt.strip().lower()
    if key == "json":
        return render_json(result)
    if key == "text":
        return render_text(result)
    if key in ("md", "markdown"):
        return render_markdown(result)
    if key == "html":
        return render_html(result)
    raise ConfigurationError(
        f"Unsupported report format {fmt!r}. Supported: text, json, markdown, html.",
        code="UNSUPPORTED_REPORT_FORMAT",
    )
