"""Build a self-contained, deterministic GameQA .pyz without third-party dependencies."""
from __future__ import annotations
import argparse
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PACKAGE_FILES = ("__init__.py", "__main__.py", "logs.py", "frames.py", "runner.py")

def build(output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    # Exclusive creation; a new release must have a new output file.
    with output.open("xb") as file, zipfile.ZipFile(file, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        def add(name: str, data: bytes) -> None:
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, data)
        add("__main__.py", b"from gameqa.__main__ import main\nraise SystemExit(main())\n")
        for name in sorted(PACKAGE_FILES):
            add("gameqa/" + name, (ROOT / "gameqa" / name).read_bytes())

def main() -> int:
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("output", type=Path)
    opt = arg.parse_args()
    try:
        build(opt.output)
    except OSError as exc:
        print(f"build_zipapp: {exc}", file=sys.stderr)
        return 2
    print(opt.output)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
