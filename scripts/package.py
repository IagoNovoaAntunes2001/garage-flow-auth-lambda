#!/usr/bin/env python3
"""Build a Lambda zip with source and pure-Python runtime dependencies."""

import argparse
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
OUTPUT = ROOT / "build" / "garage-flow-auth-lambda.zip"
FIXED_ZIP_DATE = (1980, 1, 1, 0, 0, 0)


def build_package() -> Path:
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="lambda-package-") as temporary:
        package_dir = Path(temporary)
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "--quiet",
                "--disable-pip-version-check",
                "--target",
                str(package_dir),
                "-r",
                str(ROOT / "requirements.txt"),
            ],
            check=True,
        )
        for source in sorted(SRC.rglob("*.py")):
            target = package_dir / source.relative_to(SRC)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(source.read_bytes())
        _zip_directory(package_dir, OUTPUT)
    return OUTPUT


def _zip_directory(package_dir: Path, output: Path) -> None:
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for source in sorted(package_dir.rglob("*")):
            if not source.is_file() or "__pycache__" in source.parts:
                continue
            arcname = source.relative_to(package_dir).as_posix()
            info = zipfile.ZipInfo(arcname, date_time=FIXED_ZIP_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, source.read_bytes())


def verify_package(path: Path) -> None:
    with zipfile.ZipFile(path) as archive:
        bad_member = archive.testzip()
        names = set(archive.namelist())
    if bad_member is not None:
        raise RuntimeError(f"corrupt zip member: {bad_member}")
    required = {
        "garage_flow_auth/__init__.py",
        "garage_flow_auth/handler.py",
        "pg8000/__init__.py",
    }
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
