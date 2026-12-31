# Contributing

This toolkit aims to make reproducible game QA easier for independent developers.

Please describe the QA problem, expected behavior, and a small sample that reproduces
it. Use synthetic or redacted logs; do not submit private project code, user data,
credentials, or copyrighted assets.

Run the suite before submitting a change:

```bash
python -B -m unittest discover -s tests -v
```

For changes to timing metrics, specify the percentile convention and include
a known dataset and expected output. For diagnostic interpretation, add both
a matching and a non-matching sample. Preserve the CLI exit-code contract.

The first version uses the Python standard library. Propose a dependency only if
its benefit justifies the installation, security and licensing overhead.

By contributing, you agree to license your contribution under the project’s MIT license.
