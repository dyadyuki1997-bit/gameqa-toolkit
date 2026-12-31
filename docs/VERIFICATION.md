# Verification record — 0.1.0 candidate

Local verification on 31 December 2026:
- Windows, Python 3.13.15: 22 CLI integration tests passed. The test corpus includes malformed CSV, invalid frame times, UTF-8/UTF-16, redaction of example credentials, gate semantics, process failure/timeout, and refusal to overwrite logs or zipapps.
- Portable zipapp: successfully executed `--version` and frame metrics in tests. No third-party Python package was needed.
- Synthetic baseline: 20 frame samples, p95 16.7 ms; 18 ms absolute gate passed.
- Synthetic candidate: p95 22.0 ms, +31.74% vs baseline, one hitch in 20 samples. The configured 10% regression gate returned exit code 1 as intended.
- Godot 4.8 headless: original standalone smoke script printed `GAMEQA_SMOKE_OK`; GameQA captured the original log, process exit 0, no diagnostic error/warning, and no timeout.
- Local secret scan using Gitleaks: no findings in the tested release tree. This does not guarantee that any future logs are safe to publish.

Not yet verified: other Python versions/platforms, external users, measured game-specific performance, or public distribution. The frame example uses synthetic input and the headless smoke test does not benchmark GPU rendering.
