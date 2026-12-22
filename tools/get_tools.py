"""Retrieve matching public downloads for inspection only. Never runs a Windows app."""

import argparse
import csv
import hashlib
import shutil
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile

SOURCES = {
    "ECUTalk.exe": "https://www.ecutalk.com.au/downloads/ECUTalk_v1.5.0.exe",
    "NDS1.zip": "https://nisscan.com/wp-content/uploads/Nissan-DataScan-I-ver-1_63.zip",
    "free_conzult.exe": "https://www.ecutalk.com.au/downloads/other/free_conzult.exe",
    "scantech.zip": "https://www.ecutalk.com.au/downloads/other/scantech.zip",
}


def verify(path, expected):
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError(f"{path.name} differs from the inspected release. Stopping.")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--directory",
        type=Path,
        default=Path("consult-packages"),
        help="new output directory",
    )
    args = p.parse_args()
    with Path(__file__).with_name("inventory.csv").open() as f:
        fingerprints = {row["path"]: row["sha256"] for row in csv.DictReader(f)}
    out = args.directory.resolve()
    missing = [t for t in ("curl", "bsdtar", "innoextract") if not shutil.which(t)]
    if missing:
        p.error(
            "Install missing commands first: "
            + ", ".join(missing)
            + " (Zorin packages: curl libarchive-tools innoextract)"
        )
    if out.exists():
        p.error("Choose a new folder with --directory to preserve the existing files.")
    out.mkdir(mode=0o700, parents=True)
    for name, url in SOURCES.items():
        print("Fetching", name, flush=True)
        temp = out / (name + ".part")
        try:
            subprocess.run(
                [
                    "curl",
                    "-fsSL",
                    "--proto",
                    "=https",
                    "--proto-redir",
                    "=https",
                    "--max-time",
                    "90",
                    "--max-filesize",
                    "7000000",
                    "--output",
                    str(temp),
                    url,
                ],
                check=True,
            )
            verify(temp, fingerprints[name])
            source = temp.rename(out / name)
        finally:
            temp.unlink(missing_ok=True)
        if source.suffix == ".zip":
            dest = out / (source.stem + ".parts")
            dest.mkdir()
            with ZipFile(source) as archive:
                for member in archive.namelist():
                    if member in ("serial.txt", "READ - additional steps.txt"):
                        continue
                    if (
                        Path(member).name != member
                        or "\\" in member
                        or member in (".", "..")
                    ):
                        raise ValueError("Unexpected path in ZIP")
                    target = dest / member
                    with target.open("xb") as stream:
                        stream.write(archive.read(member))
                    if target.suffix.lower() == ".cab":
                        inner = dest / (target.stem + ".parts")
                        inner.mkdir()
                        subprocess.run(
                            ["bsdtar", "-xf", str(target), "-C", str(inner)], check=True
                        )
        elif name == "free_conzult.exe":
            subprocess.run(
                [
                    "innoextract",
                    "--extract",
                    "--output-dir",
                    str(out / "unpacked-conzult"),
                    str(source),
                ],
                check=True,
            )
    for rel, digest in fingerprints.items():
        verify(out / rel, digest)
    print(f"Checked {len(fingerprints)} files in {out}. No Windows programs were run.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, subprocess.CalledProcessError, ValueError) as exc:
        sys.exit(f"Inspection incomplete. {exc}")
