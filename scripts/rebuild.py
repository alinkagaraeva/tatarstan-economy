"""Prepare and check a new version before replacing public files."""

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from build import ROOT, build
from check import check


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--refresh", action="store_true", help="collect pages and CBR first")
    parser.add_argument("--snapshot", type=Path, help="use a specific snapshot.json")
    args = parser.parse_args()
    if args.refresh and args.snapshot:
        parser.error("Choose either --refresh or --snapshot")
    if args.refresh:
        subprocess.run([sys.executable, str(ROOT / "scripts/collect.py")], check=True)
    with tempfile.TemporaryDirectory(dir=ROOT) as folder:
        tmp = Path(folder)
        out = tmp / "docs"
        build(out, args.snapshot)
        (out / "index.html").touch()
        (tmp / "report").mkdir()
        for item in ["fonts", "interface-2026-12-25.png"]:
            (tmp / "report" / item).symlink_to(ROOT / "report" / item)
        subprocess.run([sys.executable, str(ROOT / "scripts/report.py")], cwd=tmp, check=True)
        check(out)
        for file in sorted(out.iterdir(), key=lambda f: f.name == "data.js"):
            if file.name != "index.html":
                os.replace(file, ROOT / "docs" / file.name)
        os.replace(tmp / "report/report.pdf", ROOT / "report/report.pdf")


if __name__ == "__main__":
    main()
