"""Verify the frozen source snapshot, optionally restoring missing files."""
import argparse
import csv
import hashlib
from pathlib import Path
from shutil import copyfileobj
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]


def matches(path, entry):
    if not path.is_file() or path.stat().st_size != int(entry["size_bytes"]):
        return False
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() == entry["sha256"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true", help="Fetch missing inputs from the source URLs")
    args = parser.parse_args()
    directory = ROOT / "data/raw"
    directory.mkdir(exist_ok=True)
    with (ROOT / "data/raw_manifest.csv").open(newline="") as stream:
        entries = list(csv.DictReader(stream))
    for entry in entries:
        path = directory / entry["filename"]
        if args.download and not path.exists():
            partial = path.with_suffix(path.suffix + ".part")
            try:
                with urlopen(entry["url"], timeout=120) as response, partial.open("wb") as stream:
                    copyfileobj(response, stream)
                if not matches(partial, entry):
                    raise ValueError(f"Upstream snapshot differs for {path.name}; restore the archived copy")
                partial.rename(path)
            finally:
                partial.unlink(missing_ok=True)
        if not matches(path, entry):
            raise SystemExit(f"Missing input or checksum mismatch: data/raw/{path.name}")
    print(f"Verified {len(entries)} raw files against data/raw_manifest.csv")


if __name__ == "__main__":
    main()
