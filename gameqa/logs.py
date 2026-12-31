"""Bounded diagnostic summaries for local build and game logs."""
from __future__ import annotations

import codecs
from pathlib import Path
import re
from typing import Any

# A diagnostic is a review signal, not proof of failure by itself.
_ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
_ZERO_SUMMARY = re.compile(
    r"(?i)\b(?:0|no|zero)\s+(?:errors?|warnings?|failures?|failed|warned|crashes?)\b"
    r"|\b(?:errors?|warnings?|failures?|failed|crashes?)\s*[:=]\s*0\b"
)
_ERROR = re.compile(
    r"(?i)\b(?:errors?|fatal|panic|crash(?:ed|es)?|failed|failure|failures|"
    r"traceback|exception|assertion|timeout|aborted|corrupt(?:ed)?|"
    r"unhandled|ошиб\w*|критическ\w*|сбой|отказ\w*)\b"
    r"|\b\w+(?:Error|Exception):|\b(?:LNK|MSB|C)\d{4}\b"
)
_WARNING = re.compile(r"(?i)\b(?:warning|warnings|warn|предупрежд\w*)\b")
_AUTH = re.compile(r"(?i)(\b(?:authorization\s*[:=]\s*)?(?:bearer|basic)\s+)[^\s,;\"']+")
_QUOTED_CREDENTIAL = re.compile(
    r"""(?ix)(\b(?:api[_-]?key|access[_-]?token|auth[_-]?token|token|password|secret)\b
    ["']?\s*[:=]\s*)(?:"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')"""
)
_CREDENTIAL = re.compile(
    r"""(?ix)(\b(?:api[_-]?key|access[_-]?token|auth[_-]?token|token|password|secret)\b
    ["']?\s*[:=]\s*["']?)([^\s,"';}]+)"""
)
_URL_CREDENTIALS = re.compile(r"(?i)(https?://)[^/\s@]+:[^/\s@]+@")

def text_encoding(path: Path) -> str:
    with path.open("rb") as stream:
        bom = stream.read(4)
    if bom.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return "utf-16"
    return "utf-8-sig"

def sanitize(text: str, max_chars: int = 500) -> str:
    """Best-effort redaction, never a guarantee that a log is safe to share."""
    text = _CONTROL.sub("", _ANSI.sub("", text)).strip()
    text = _AUTH.sub(r"\1[REDACTED]", text)
    text = _QUOTED_CREDENTIAL.sub(lambda match: match.group(1) + '"[REDACTED]"', text)
    text = _CREDENTIAL.sub(r"\1[REDACTED]", text)
    text = _URL_CREDENTIALS.sub(r"\1[REDACTED]@", text)
    if len(text) > max_chars:
        return text[:max_chars - 1] + "…"
    return text

def severity(line: str) -> str | None:
    line = _ZERO_SUMMARY.sub("", _ANSI.sub("", line))
    if _ERROR.search(line):
        return "error"
    if _WARNING.search(line):
        return "warning"
    return None

def analyze_log(
    path: Path,
    *,
    max_findings: int = 20,
    process_exit_code: int | None = None,
    fail_on: str = "never",
) -> dict[str, Any]:
    counts = {"error": 0, "warning": 0}
    findings: list[dict[str, Any]] = []
    lines = 0
    decode_replacements = 0
    with path.open("r", encoding=text_encoding(path), errors="replace") as stream:
        for lines, line in enumerate(stream, 1):
            decode_replacements += line.count("\ufffd")
            level = severity(line)
            if level is None:
                continue
            counts[level] += 1
            if len(findings) < max_findings:
                findings.append({"line": lines, "severity": level, "text": sanitize(line)})
    gate_failed = (
        fail_on == "error" and counts["error"] > 0
        or fail_on == "warning" and sum(counts.values()) > 0
    )
    failed = gate_failed or process_exit_code not in (0, None)
    assessment = "failed" if failed else "passed" if process_exit_code == 0 else "unknown"
    return {
        "schema_version": 1,
        "kind": "log",
        "file": path.name,
        "line_count": lines,
        "counts": counts,
        "findings": findings,
        "omitted_findings": sum(counts.values()) - len(findings),
        "decode_replacements": decode_replacements,
        "process_exit_code": process_exit_code,
        "gate_failed": gate_failed,
        "assessment": assessment,
    }
