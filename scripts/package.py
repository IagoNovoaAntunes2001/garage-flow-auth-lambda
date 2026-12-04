#!/usr/bin/env python3
"""Build a deterministic source-only Lambda package skeleton."""

import argparse
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
OUTPUT = ROOT / "build" / "garage-flow-auth-lambda.zip"
FIXED_ZIP_DATE = (1980, 1, 1, 0, 0, 0)


def build_package() -> Path:
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(OUTPUT, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for source in sorted(SRC.rglob("*.py")):
            arcname = source.relative_to(SRC).as_posix()
            info = zipfile.ZipInfo(arcname, date_time=FIXED_ZIP_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, source.read_bytes())
    return OUTPUT


def verify_package(path: Path) -> None:
    with zipfile.ZipFile(path) as archive:
        bad_member = archive.testzip()
        names = set(archive.namelist())
    if bad_member is not None:
        raise RuntimeError(f"corrupt zip member: {bad_member}")
    required = {"garage_flow_auth/__init__.py", "garage_flow_auth/handler.py"}
    missing = sorted(required - names)
    if missing:
        raise RuntimeError(f"package missing required members: {missing}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify", action="store_true", help="verify package contents after building")
    args = parser.parse_args()

    package = build_package()
    if args.verify:
        verify_package(package)
    print(package.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
