#!/usr/bin/env python3
"""Build a portable Python zipapp without pip, model files, or local data."""
import argparse
import hashlib
import io
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def build(out: Path):
    entries = {"__main__.py": b"from reelqc.cli import main\nraise SystemExit(main())\n",
               "LICENSE": (ROOT / "LICENSE").read_bytes()}
    for path in sorted((ROOT / "src/reelqc").glob("*.py")):
        if path.is_symlink():
            raise ValueError(f"Refusing symlink: {path.name}")
        entries[f"reelqc/{path.name}"] = path.read_bytes()
    # Explicit entry metadata and stored bytes make the result deterministic across platforms.
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_STORED) as archive:
        for name, data in sorted(entries.items()):
            info = zipfile.ZipInfo(name, (2020, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data)
    payload = stream.getvalue()
    with out.open("xb") as f:
        f.write(payload)
    print(f"{out.name}: {len(payload)} bytes; SHA-256 {hashlib.sha256(payload).hexdigest()}")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    try:
        build(args.out)
    except (OSError, ValueError) as e:
        p.exit(2, f"build-standalone: {e}\n")


if __name__ == "__main__":
    main()
