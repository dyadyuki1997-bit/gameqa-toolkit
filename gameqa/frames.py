"""Deterministic frame-time metrics and optional regression gates."""
from __future__ import annotations

import csv
import math
from pathlib import Path
import statistics
from typing import Any

from .logs import text_encoding

class FrameDataError(ValueError):
    """Malformed benchmark input."""

def read_frame_times(path: Path, column: str) -> list[float]:
    with path.open("r", encoding=text_encoding(path), newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        if not reader.fieldnames or column not in reader.fieldnames:
            raise FrameDataError(f"CSV is missing '{column}' column")
        if reader.fieldnames.count(column) != 1:
            raise FrameDataError(f"CSV has duplicate '{column}' columns")
        values: list[float] = []
        for row in reader:
            try:
                raw = row.get(column)
                if None in row or raw is None:
                    raise ValueError()
                value = float(raw)
                if not math.isfinite(value) or not 1e-6 <= value <= 3_600_000:
                    raise ValueError()
            except (TypeError, ValueError):
                raise FrameDataError(f"row {reader.line_num}: '{column}' must be a finite frame duration between 0.000001 and 3600000 ms") from None
            values.append(value)
    if not values:
        raise FrameDataError("CSV contains no frame-time samples")
    return values

def nearest_rank(sorted_values: list[float], percentile: float) -> float:
    return sorted_values[max(0, math.ceil(len(sorted_values) * percentile) - 1)]

def metrics(values: list[float], hitch_ms: float) -> dict[str, Any]:
    ordered = sorted(values)
    mean = statistics.fmean(values)
    hitches = sum(value >= hitch_ms for value in values)
    return {
        "sample_count": len(values),
        "mean_ms": mean,
        "fps": 1000 / mean,
        "p50_ms": nearest_rank(ordered, 0.50),
        "p95_ms": nearest_rank(ordered, 0.95),
        "p99_ms": nearest_rank(ordered, 0.99),
        "max_ms": ordered[-1],
        "hitch_threshold_ms": hitch_ms,
        "hitches": hitches,
        "hitch_pct": 100 * hitches / len(values),
    }

def analyze_frames(
    path: Path, *, column: str = "frame_ms", hitch_ms: float = 33.333,
    baseline: Path | None = None, max_p95_ms: float | None = None,
    max_regression_pct: float | None = None,
) -> dict[str, Any]:
    if max_regression_pct is not None and baseline is None:
        raise FrameDataError("--max-regression-pct requires --baseline")
    candidates = metrics(read_frame_times(path, column), hitch_ms)
    reasons: list[str] = []
    if max_p95_ms is not None and candidates["p95_ms"] > max_p95_ms:
        reasons.append(f"p95 exceeds {max_p95_ms:g} ms")
    comparison = None
    if baseline is not None:
        reference = metrics(read_frame_times(baseline, column), hitch_ms)
        percent = (candidates["p95_ms"] / reference["p95_ms"] - 1) * 100
        comparison = {
            "baseline_file": baseline.name,
            "baseline": reference,
            "p95_change_pct": percent,
            "fps_change_pct": (candidates["fps"] / reference["fps"] - 1) * 100,
            "hitch_pct_point_change": candidates["hitch_pct"] - reference["hitch_pct"],
        }
        if max_regression_pct is not None and percent > max_regression_pct + 1e-10:
            reasons.append(f"p95 regression exceeds {max_regression_pct:g}%")
    return {
        "schema_version": 1, "kind": "frames", "file": path.name,
        "column": column, **candidates, "comparison": comparison,
        "gate_failed": bool(reasons), "gate_reasons": reasons,
        "assessment": "failed" if reasons else "passed" if
            max_p95_ms is not None or max_regression_pct is not None else "unknown",
    }
