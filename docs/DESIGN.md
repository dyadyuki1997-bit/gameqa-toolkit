# Design and evidence model

GameQA is intentionally a small tool, not a game engine or an AI testing assistant.

## Boundaries

1. **Collect:** an explicitly launched local process can write its stdout and
   stderr to a new log. An existing engine test can instead supply its own log.
2. **Analyze:** log diagnostics and CSV timing samples are interpreted locally.
   Diagnostics are review signals; exit codes and explicit gates are independent.
3. **Compare:** a baseline is provided by the caller. The toolkit does not change
   frame samples or substitute estimated frame rates for observed measurements.
4. **Report:** small human-readable output or structured JSON; original evidence
   remains on disk. Missing process-exit metadata yields an unknown assessment.

No hosted service, telemetry, account, model, installer, credentials, or runtime
third-party Python package is required.

## JSON schema (v1)

All reports include a numeric `schema_version`, `kind`, `assessment` and
`gate_failed`. Assessments are `unknown`, `passed`, or `failed`. Logs include
`counts`, `findings`, `omitted_findings`, `process_exit_code`, and decoding
replacement count. Frame reports include sample count, mean, derived FPS, nearest-rank
percentiles, maximum, hitch count and percentage, gate reasons, and optional
baseline metrics and changes. Run reports add duration and timeout status.

## Constraints

Frame time must be measured by the calling game or capture harness; GameQA does
not inject into processes. CSV parsing stores the sample list and sorts it, so
memory and CPU are proportional to the sample set. Very large traces should be
recorded in bounded benchmark windows. The log summarizer streams lines and
bounds output, but an exceptionally large individual line may still use memory.

A run executes the user-supplied argument list directly with no automatic shell.
An explicit interpreter may execute a trusted script. The direct process is
terminated on a timeout; processes it spawned may survive. Use your engine's
documented shutdown procedures and a CI job timeout for process-tree isolation.

## Release quality bar

- CLI tests exercise actual subprocesses and file formats.
- Example baseline comparisons deliberately include a failing gate.
- No claim of gameplay quality, security certification or real-world performance
  is inferred from these checks alone. Human play-tests remain necessary.
