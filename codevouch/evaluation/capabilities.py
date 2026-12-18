"""Honest capability matrix describing supported and unsupported COBOL/Java features."""

from __future__ import annotations

from typing import Any


CAPABILITY_MATRIX: dict[str, Any] = {
    "engine_version": "0.2.0",
    "modes": {
        "mode_a_offline": {
            "name": "Offline output comparison",
            "requires_docker": False,
            "requires_compilers": False,
            "requires_ai_key": False,
            "status": "supported",
        },
        "mode_b_local": {
            "name": "Local isolated batch execution",
            "requires_docker": False,
            "requires_compilers": True,
            "requires_ai_key": False,
            "status": "supported_when_compilers_installed",
        },
        "mode_b_sandbox": {
            "name": "Docker sandbox verification (VALENGN/INTCALC)",
            "requires_docker": True,
            "requires_compilers": False,
            "requires_ai_key": False,
            "status": "supported_in_repository_compose",
        },
        "mode_c_ai": {
            "name": "Optional AI-assisted rule extraction, translation, and repair",
            "requires_docker": False,
            "requires_compilers": False,
            "requires_ai_key": True,
            "status": "optional",
        },
    },
    "languages": {
        "original": {
            "cobol": {
                "status": "supported_subset",
                "compiler": "GnuCOBOL (cobc)",
                "supported_patterns": [
                    "Simple batch stdin/stdout programs",
                    "Fixed-format and free-format COBOL source",
                    "PIC X(n), PIC 9(n), PIC S9(n)V9(m), DISPLAY, COMP-3 copybooks",
                    "Sequential/text report outputs",
                    "Decimal values and YYYYMMDD / YYYY-MM-DD / MM/DD/YYYY dates",
                ],
                "unsupported_dialects": [
                    "CICS online transactions",
                    "IMS/DB and IMS/DC",
                    "Embedded EXEC SQL / DB2",
                    "VSAM KSDS/RRDS/ESDS random access",
                    "JCL multi-step job orchestration and SORT/MERGE utilities",
                    "Proprietary IBM/Micro Focus compiler extensions not in GnuCOBOL",
                ],
            }
        },
        "translated": {
            "java": {
                "status": "supported_subset",
                "compiler": "OpenJDK 17+ (javac/java)",
                "supported_patterns": [
                    "Single-file batch Java programs reading stdin and writing stdout",
                    "Packaged repository translations (`VALENGN`, `INTCALC`) via Docker sandbox",
                    "BigDecimal monetary math and pinned java.time.Clock",
                ],
                "unsupported_patterns": [
                    "Multi-module Maven/Gradle web apps in local runner",
                    "External network calls or database access inside sandbox",
                ],
            }
        },
    },
    "comparison_policies": {
        "strict-v2": "Default. Exact comparison, preserves whitespace, leading/trailing zeros, signed zero, and flags '%' differences.",
        "decimal-normalized": "Decimal value equality with trailing whitespace trimmed; still flags '%' differences strictly.",
        "legacy-v1": "Historical C3 compatibility mode matching earlier benchmark replay (trims trailing whitespace, ignores '%' after rate).",
    },
    "providers": {
        "mock": {"status": "supported_offline"},
        "gemini": {"status": "implemented_via_backend_client"},
        "openai": {"status": "adapter_implemented_unverified_live"},
        "anthropic": {"status": "adapter_implemented_unverified_live"},
    },
}


def format_capabilities_text() -> str:
    lines = [
        f"CodeVouch Capabilities (v{CAPABILITY_MATRIX['engine_version']})",
        "",
        "Execution Modes:",
    ]
    for key, info in CAPABILITY_MATRIX["modes"].items():
        lines.append(f"  - {key}: {info['name']} [{info['status']}]")
    cobol = CAPABILITY_MATRIX["languages"]["original"]["cobol"]
    lines.append("")
    lines.append(f"COBOL ({cobol['compiler']}) — Supported subset:")
    for item in cobol["supported_patterns"]:
        lines.append(f"  + {item}")
    lines.append("COBOL — Explicitly unsupported:")
    for item in cobol["unsupported_dialects"]:
        lines.append(f"  - {item}")
    lines.append("")
    lines.append("Comparison Policies:")
    for name, desc in CAPABILITY_MATRIX["comparison_policies"].items():
        lines.append(f"  * {name}: {desc}")
    lines.append("")
    lines.append("AI Providers:")
    for name, info in CAPABILITY_MATRIX["providers"].items():
        lines.append(f"  * {name}: {info['status']}")
    return "\n".join(lines) + "\n"
