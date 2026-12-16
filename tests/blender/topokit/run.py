#!/usr/bin/env python3
"""Run a test script with the bpy module in an isolated Blender user dir.
Usage: python tests/blender/topokit/run.py [script.py] [args...]   (default: smoke_addon.py)
The python running this needs the bpy wheel (pip install -r tests/requirements.txt)."""
import os
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent

script = sys.argv[1] if len(sys.argv) > 1 else "smoke_addon.py"
with tempfile.TemporaryDirectory() as home:
    env = dict(os.environ, HOME=home, BLENDER_USER_RESOURCES=home)
    r = subprocess.run([sys.executable, str(HERE / script), *sys.argv[2:]], cwd=HERE, env=env)
sys.exit(r.returncode)
