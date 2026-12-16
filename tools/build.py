#!/usr/bin/env python3
"""Build every add-on in ./addons into ./repo and generate the
Blender extension repository listing (index.json + index.html).

./repo is committed: Blender reads it straight from GitHub
(raw.githubusercontent.com), so no GitHub Pages or releases are needed.

Usage:  python tools/build.py
No Blender needed: uses Blender's own stand-alone extension tool
(tools/blender_ext.py, copied from Blender, GPL-2.0-or-later).
"""
import pathlib
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
ADDONS = ROOT / "addons"
DIST = ROOT / "repo"
TOOL = ROOT / "tools" / "blender_ext.py"


def run(*args):
    print("+", " ".join(str(a) for a in args))
    subprocess.run([sys.executable, str(TOOL), *map(str, args)], check=True)


def main():
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()
    addons = sorted(p.parent for p in ADDONS.glob("*/blender_manifest.toml"))
    if not addons:
        sys.exit("no add-ons found")
    for src in addons:
        run("validate", src)
        run("build", "--source-dir", src, "--output-dir", DIST)
    run("server-generate", "--repo-dir", DIST, "--html")
    print(f"\nBuilt {len(addons)} add-on(s) into {DIST}")


if __name__ == "__main__":
    main()
