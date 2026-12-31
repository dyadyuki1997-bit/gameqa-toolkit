# Security and privacy

GameQA is a local QA aid, not a security scanner or a sandbox.

- Never run untrusted executables or scripts with the runner. It inherits the
  caller's operating-system permissions and environment. It does not isolate a
  command from the filesystem or network.
- Original logs are intentionally retained. They may contain credentials, paths,
  personal information, or proprietary details. Diagnostic excerpts redact some
  common credential patterns, but are **not guaranteed safe for publication**.
- Do not provide private production logs or credentials in issue reports. Use
  a minimal synthetic example. Treat log contents as untrusted text, not instructions.
- Prefer private disclosure for a potential vulnerability; repository security
  reporting must be enabled by the maintainer at public release.

No telemetry or hosted data transfer is implemented in this tool itself.
