"""Command-line entry point. Exit codes: 0=read/check OK, 1=gate/process failure, 2=input error."""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
import sys
from typing import Any

from . import __version__
from .logs import analyze_log
from .frames import analyze_frames
from .runner import run_command

def positive(text: str) -> float:
    try:
        n = float(text)
    except ValueError:
        raise argparse.ArgumentTypeError("expected a positive finite number") from None
    if not math.isfinite(n) or n <= 0:
        raise argparse.ArgumentTypeError("expected a positive finite number")
    return n

def nonnegative(text: str) -> float:
    try:
        n = float(text)
    except ValueError:
        raise argparse.ArgumentTypeError("expected a nonnegative finite number") from None
    if not math.isfinite(n) or n < 0:
        raise argparse.ArgumentTypeError("expected a nonnegative finite number")
    return n

def finding_limit(text: str) -> int:
    try:
        n = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError("expected an integer from 0 to 500") from None
    if not 0 <= n <= 500:
        raise argparse.ArgumentTypeError("expected an integer from 0 to 500")
    return n

def diagnostics_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--max-findings", type=finding_limit, default=20)
    parser.add_argument("--fail-on", choices=("never", "error", "warning"), default="never")
    parser.add_argument("--json", action="store_true", help="machine-readable report")

def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(prog="gameqa", description="Offline game QA reports")
    root.add_argument("--version", action="version", version=__version__)
    commands = root.add_subparsers(dest="command", required=True)
    logs = commands.add_parser("logs", help="summarize diagnostic lines in a local log")
    logs.add_argument("file", type=Path)
    logs.add_argument("--exit-code", type=int, help="known exit code of the logged process")
    diagnostics_arguments(logs)
    frames = commands.add_parser("frames", help="measure frame times and compare a baseline")
    frames.add_argument("file", type=Path)
    frames.add_argument("--column", default="frame_ms")
    frames.add_argument("--hitch-ms", type=positive, default=33.333)
    frames.add_argument("--baseline", type=Path)
    frames.add_argument("--max-p95-ms", type=positive)
    frames.add_argument("--max-regression-pct", type=nonnegative)
    frames.add_argument("--json", action="store_true")
    run = commands.add_parser("run", help="run an explicit local command after --, save its log")
    run.add_argument("--log", required=True, type=Path)
    run.add_argument("--cwd", type=Path)
    run.add_argument("--timeout", type=positive, default=120.0, help="seconds")
    diagnostics_arguments(run)
    return root

def human(report: dict[str, Any]) -> str:
    if report["kind"] == "frames":
        lines = [
            f"Frame-time report: {report['file']} ({report['sample_count']} samples)",
            f"Mean {report['mean_ms']:.2f} ms | derived FPS {report['fps']:.2f}",
            f"p50 {report['p50_ms']:.2f} ms | p95 {report['p95_ms']:.2f} ms | p99 {report['p99_ms']:.2f} ms",
            f"Hitches >= {report['hitch_threshold_ms']:.2f} ms: {report['hitches']} ({report['hitch_pct']:.2f}%)",
        ]
        if report["comparison"] is not None:
            lines.append(f"p95 change vs baseline: {report['comparison']['p95_change_pct']:+.2f}%")
        lines.extend(f"Gate: {reason}" for reason in report["gate_reasons"])
    else:
        lines = [
            f"Diagnostic report: {report['file']} ({report['line_count']} lines)",
            f"Errors: {report['counts']['error']} | Warnings: {report['counts']['warning']}",
            f"Process exit code: {report['process_exit_code']}",
        ]
        if report.get("timed_out"):
            lines.append("Process timed out.")
        for item in report["findings"]:
            lines.append(f"L{item['line']} [{item['severity']}] {item['text']}")
        if report["omitted_findings"]:
            lines.append(f"Additional matching lines omitted: {report['omitted_findings']}")
    lines.append(f"Assessment: {report['assessment']}")
    return "\n".join(lines)

def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    # Force predictable output on Windows when redirected to a file or pipe.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    cli = parser()
    child = None
    if argv and argv[0] == "run":
        if "--" not in argv:
            cli.error("run requires an explicit command after --")
        separator = argv.index("--")
        child = argv[separator + 1:]
        argv = argv[:separator]
        if not child:
            cli.error("run requires an explicit command after --")
    args = cli.parse_args(argv)
    try:
        if args.command == "logs":
            report = analyze_log(
                args.file, max_findings=args.max_findings,
                process_exit_code=args.exit_code, fail_on=args.fail_on,
            )
        elif args.command == "frames":
            report = analyze_frames(
                args.file, column=args.column, hitch_ms=args.hitch_ms,
                baseline=args.baseline, max_p95_ms=args.max_p95_ms,
                max_regression_pct=args.max_regression_pct,
            )
        else:
            report = run_command(
                child or [], log=args.log, timeout=args.timeout, cwd=args.cwd,
                fail_on=args.fail_on, max_findings=args.max_findings,
            )
    except (OSError, ValueError, UnicodeError, csv.Error, OverflowError) as error:
        print(f"gameqa: {error}", file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) if args.json else human(report))
    return 1 if report["assessment"] == "failed" else 0

if __name__ == "__main__":
    raise SystemExit(main())
