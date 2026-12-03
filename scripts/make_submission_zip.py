#!/usr/bin/env python3
"""Build the Group 3 submission archive, omitting development and external-data files."""
import argparse
import os
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "dist" / "AIana_Group3.zip"
EXCLUDED_DIRS = {
    ".git",
    ".venv",
    "__pycache__",
    "reference_code",
    ".pytest_cache",
    ".ruff_cache",
    "dist",
}


def excluded(relative_path, output_path):
    parts = relative_path.parts
    if any(part in EXCLUDED_DIRS for part in parts):
        return True
    if parts[:2] in (("data", "external"), ("data", "fake_raw")):
        return True
    if parts[:2] == ("saved_models", "tts_cache"):
        return True
    if relative_path.suffix in (".pyc", ".pyo"):
        return True
    if relative_path.name == ".env" or relative_path.suffix == ".key" or relative_path.name.startswith("secrets."):
        return True
    return (ROOT / relative_path).resolve() == output_path.resolve()


def build_zip(output=DEFAULT_OUTPUT):
    output = Path(output).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    included = 0
    with ZipFile(output, "w", compression=ZIP_DEFLATED, compresslevel=9) as archive:
        for current, directories, filenames in os.walk(ROOT, topdown=True):
            current_path = Path(current)
            relative_directory = current_path.relative_to(ROOT)
            directories[:] = sorted(
                name
                for name in directories
                if not excluded(relative_directory / name, output)
            )
            for filename in sorted(filenames):
                file_path = current_path / filename
                relative_path = file_path.relative_to(ROOT)
                if excluded(relative_path, output) or file_path.is_symlink() or not file_path.is_file():
                    continue
                archive.write(file_path, arcname=relative_path.as_posix())
                included += 1

    size = output.stat().st_size
    print(f"Created {output}")
    print(f"Files: {included}")
    print(f"Size: {size} bytes ({size / (1024 * 1024):.2f} MiB)")
    return included, size


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    build_zip(args.out)


if __name__ == "__main__":
    main()
