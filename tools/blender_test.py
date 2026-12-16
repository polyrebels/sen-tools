#!/usr/bin/env python3
"""Run a test script from tests/blender/<area>/ in a real Blender, headless,
with an empty temporary Blender user dir. No bpy wheel needed.

Usage:
    python tools/blender_test.py [--blender EXE] [--area topokit] [script.py] [args...]

script defaults to smoke_addon.py. The Blender executable comes from --blender,
else from the environment variable SEN_BLENDER, else "blender" on PATH.
Exit code is the exit code of the script (1 on an uncaught exception).
"""
import argparse
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]

# Runs inside Blender. Blender does not put the script folder on sys.path and
# passes its own argv, so set both before running the test script.
BOOTSTRAP = r"""
import os, runpy, sys, traceback
argv = sys.argv[sys.argv.index("--") + 1:]
folder, script, args = argv[0], argv[1], argv[2:]
sys.path.insert(0, folder)
os.chdir(folder)
sys.argv = [os.path.join(folder, script), *args]
code = 0
try:
    runpy.run_path(sys.argv[0], run_name="__main__")
except SystemExit as e:
    code = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
except BaseException:
    traceback.print_exc()
    code = 1
sys.stdout.flush()
sys.stderr.flush()
os._exit(code)
"""


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--blender", default=os.environ.get("SEN_BLENDER") or "blender",
                   help="Blender executable (default: $SEN_BLENDER or blender on PATH)")
    p.add_argument("--area", default="topokit", help="folder under tests/blender/")
    p.add_argument("script", nargs="?", default="smoke_addon.py")
    p.add_argument("args", nargs=argparse.REMAINDER)
    a = p.parse_args()

    exe = shutil.which(a.blender) or a.blender
    if not pathlib.Path(exe).is_file():
        sys.exit(f"Blender not found: {a.blender} (use --blender or SEN_BLENDER)")
    folder = ROOT / "tests" / "blender" / a.area
    if not (folder / a.script).is_file():
        sys.exit(f"Test script not found: {folder / a.script}")

    with tempfile.TemporaryDirectory(prefix="sen_blender_") as home:
        env = dict(os.environ, HOME=home, BLENDER_USER_RESOURCES=home)
        cmd = [exe, "--background", "--factory-startup", "--python-expr", BOOTSTRAP,
               "--", str(folder), a.script, *a.args]
        r = subprocess.run(cmd, env=env)
    sys.exit(r.returncode)


if __name__ == "__main__":
    main()
