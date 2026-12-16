#!/usr/bin/env python3
"""Check that ./repo matches the sources in ./addons:
every add-on has a zip for its current version, the zip contains exactly
the current source files, and index.json lists the right hash.
Usage:  python tools/check.py"""
import hashlib
import json
import pathlib
import sys
import tomllib
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
REPO = ROOT / "repo"
SKIP_DIRS = {"__pycache__"}
SKIP_NAMES = {"README.md"}


def main():
    errors = []
    index = json.loads((REPO / "index.json").read_text())
    listed = {d["id"]: d for d in index["data"]}
    for manifest in sorted((ROOT / "addons").glob("*/blender_manifest.toml")):
        src = manifest.parent
        meta = tomllib.loads(manifest.read_text())
        aid, ver = meta["id"], meta["version"]
        zpath = REPO / f"{aid}-{ver}.zip"
        if not zpath.exists():
            errors.append(f"{aid}: {zpath.name} missing")
            continue
        entry = listed.get(aid)
        digest = "sha256:" + hashlib.sha256(zpath.read_bytes()).hexdigest()
        if not entry or entry["version"] != ver or entry["archive_hash"] != digest:
            errors.append(f"{aid}: index.json does not match {zpath.name}")
        want = {p.relative_to(src).as_posix(): p.read_bytes()
                for p in src.rglob("*")
                if p.is_file() and p.name not in SKIP_NAMES and not p.suffix == ".pyc"
                and not SKIP_DIRS & set(p.relative_to(src).parts)}
        with zipfile.ZipFile(zpath) as z:
            have = {n: z.read(n) for n in z.namelist() if not n.endswith("/")}
        if want != have:
            diff = sorted(set(want) ^ set(have)) or sorted(k for k in want if want[k] != have.get(k))
            errors.append(f"{aid}: zip differs from sources ({', '.join(diff)})")
    for e in errors:
        print("ERROR:", e)
    if errors:
        sys.exit("repo/ is out of date - run 'python tools/build.py' and commit the result")
    print("repo/ is up to date")


if __name__ == "__main__":
    main()
