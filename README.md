# GameQA Toolkit

**A lightweight, offline quality gate for game development.**  
v0.1.0 — initial release candidate.

GameQA turns local test logs and frame-time measurements into compact, repeatable reports.
It helps small teams answer three questions before shipping a change:

- Did the process complete successfully, and which diagnostic lines need review?
- Did frame pacing get worse than a known baseline?
- Can the same QA evidence be collected again without a cloud service or an AI model?

The toolkit is inspired by the recurring local QA work of several independent game projects.
This implementation is standalone and contains no game assets, saves, private game source,
credentials, or bundled third-party engines.

## Quick start

Requirements: Python 3.10+ (standard library only). Tested on Windows with Python 3.13.
Other supported Python versions/platforms are intended, but have not yet been verified.

From this directory:

```bash
python -B -m gameqa --version
python -B -m gameqa logs examples/sample.log --json
python -B -m gameqa frames examples/baseline.csv --max-p95-ms 18
python -B -m gameqa frames examples/candidate.csv --baseline examples/baseline.csv --max-regression-pct 10
```

The sample candidate is deliberately slower than the baseline, so the final command exits
with code **1**. It is a synthetic regression demonstration, not measured game performance.

To record an explicit local process and its diagnostic report:

```bash
python -B -m gameqa run --log qa-example.log --timeout 20 -- python -c "print('Synthetic QA completed')"
```

The log is created exclusively. Existing files are never overwritten by the runner. Choose
a new filename if repeating the command. GameQA makes no network requests itself.

## Commands

| Command | Input | Result |
|---|---|---|
| `logs` | UTF-8/UTF-16 text log | Error/warning counts, line numbers, bounded diagnostic excerpts |
| `frames` | CSV of durations in milliseconds | Derived FPS, p50/p95/p99, maximum, hitches and optional baseline |
| `run` | An explicit local command after `--` | Original combined stdout/stderr log, exit status, timeout and diagnostic summary |

Each command accepts `--json` for machine-readable output with `schema_version: 1`.

### Log interpretation

```bash
python -B -m gameqa logs examples/sample.log --exit-code 0 --fail-on error --max-findings 10
```

- Diagnostics are heuristic; a line mentioning an error may describe an expected test case.
- A log alone does not establish a successful test. With no process exit code and no failing
  gate, the assessment is **unknown**.
- A supplied nonzero exit code or a failed explicit gate makes the command fail.
- `--fail-on never` (default) does not treat diagnostics alone as test failures.
- `--fail-on error` gates errors; `--fail-on warning` gates either errors or warnings.
- Common credential patterns are redacted in *summaries* on a best-effort basis.
  Raw logs are kept unchanged and can still contain secrets; never publish them blindly.
- UTF-8 decoding replacements, omitted matching lines and original line numbers are reported.

### Frame-time interpretation

CSV format:

```csv
index,frame_ms
0,16.0
1,16.7
2,25.0
```

Use `--column` for another column name. Values must be finite frame durations between
0.000001 and 3,600,000 milliseconds. Blank/malformed values are rejected.

Percentiles use the nearest-rank definition (`ceil(p × N)`), and FPS is
`1000 / mean(frame_ms)`. A hitch is a sample greater than or equal to `--hitch-ms`
(default 33.333). Gates are optional and inclusive at their limit:

- `--max-p95-ms 20`: fail when p95 exceeds 20 ms.
- `--baseline previous.csv --max-regression-pct 10`: fail when the candidate p95
  is more than 10% above the baseline.

Collect comparable frame intervals on the same hardware, resolution, quality settings,
scene, warm-up, and sampling procedure. A high derived FPS in a synthetic or offscreen
test is not proof of actual display smoothness, good gameplay, or network stability.

### Game-engine example (Godot 4)

The original tiny headless smoke scene under `examples/godot-smoke` checks a simple
deterministic game-rule invariant. It contains no production game code.

```bash
python -B -m gameqa run --log godot-smoke.log --timeout 30 -- godot --headless --path examples/godot-smoke --script res://smoke.gd
```

Use your installed trusted Godot executable (absolute path if necessary). The engine
is **not** bundled. This smoke example does not measure rendered frame performance.
The runner is not an OS sandbox, process-tree supervisor, or general hidden-window
tool. Only run trusted commands, and use the engine's own headless option.

### Exit codes

| Code | Meaning |
|---:|---|
| 0 | Report generated successfully and any specified gate passed |
| 1 | Supplied process failed, timed out, or an explicit QA gate failed |
| 2 | Invalid input, inaccessible file, or invalid command invocation |

A zero exit code on a report without a gate means evaluation completed, not proof
that a whole game passed.

## Development and portable build

```bash
python -B -m unittest discover -s tests -v
python -B tools/build_zipapp.py release/gameqa-0.1.0.pyz
python -B release/gameqa-0.1.0.pyz --version
```

The ZIP application contains only the CLI package and its entry point. The build tool
does not fetch dependencies and refuses to overwrite an existing output.

See [Design](docs/DESIGN.md), [Contributing](CONTRIBUTING.md) and [Security](SECURITY.md).
Licensed under the [MIT License](LICENSE). See [local verification evidence](docs/VERIFICATION.md).
