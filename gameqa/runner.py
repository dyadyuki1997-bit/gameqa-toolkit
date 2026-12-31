"""Run an explicitly supplied local command and retain its original log."""
from __future__ import annotations

from pathlib import Path
import os
import subprocess
import time
from typing import Any

from .logs import analyze_log

def run_command(
    command: list[str], *, log: Path, timeout: float,
    cwd: Path | None = None, fail_on: str = "never", max_findings: int = 20,
) -> dict[str, Any]:
    if not command:
        raise ValueError("an explicit command is required after --")
    if os.name == "nt" and Path(command[0]).suffix.lower() in {".bat", ".cmd"}:
        raise ValueError("use an explicit interpreter for trusted Windows batch scripts")
    if cwd is not None and not cwd.is_dir():
        raise ValueError("--cwd must be an existing directory")
    started = time.monotonic()
    timed_out = False
    exit_code = None
    # Exclusive creation: never overwrite the caller's prior evidence.
    with log.open("xb") as stream:
        try:
            completed = subprocess.run(
                command, cwd=cwd, stdin=subprocess.DEVNULL,
                stdout=stream, stderr=subprocess.STDOUT,
                timeout=timeout, shell=False, check=False,
            )
            exit_code = completed.returncode
        except subprocess.TimeoutExpired:
            timed_out = True
    result = analyze_log(
        log, max_findings=max_findings, process_exit_code=exit_code,
        fail_on=fail_on,
    )
    result.update({
        "kind": "run",
        "timed_out": timed_out,
        "duration_seconds": round(time.monotonic() - started, 3),
    })
    if timed_out:
        result["assessment"] = "failed"
    return result
