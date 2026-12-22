"""Run the STEP/STL export inside `freecadcmd`.

FreeCAD's geometry kernel works from plain Python, but its STEP writer needs the full
application start-up that `freecadcmd` performs (in plain Python it exits silently).
So geometry, validation and previews run in-process, and exports go through freecadcmd.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

BOOTSTRAP = (
    "import os, sys, json\n"
    "sys.path.insert(0, os.environ['VARAHI_REPO'])\n"
    "from varahi.pod import PodConfig, export\n"
    "info = export(PodConfig.load(os.environ['VARAHI_CONFIG']), os.environ['VARAHI_OUT'])\n"
    "open(os.environ['VARAHI_RESULT'], 'w').write(json.dumps(info))\n"
)


def freecadcmd() -> str:
    exe = os.environ.get("FREECADCMD") or shutil.which("freecadcmd") or shutil.which("FreeCADCmd")
    if not exe:
        raise RuntimeError("freecadcmd not found. Install FreeCAD (e.g. `sudo apt install freecad`) or set FREECADCMD.")
    return exe


def export_with_freecad(config_path: str | Path, out_dir: str | Path, timeout: int = 300) -> dict:
    out_dir = Path(out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        result = Path(tmp) / "result.json"
        # freecadcmd -c only copes with a single line, so run the bootstrap from a file.
        script = Path(tmp) / "bootstrap.py"
        script.write_text(BOOTSTRAP)
        env = {
            **os.environ,
            "VARAHI_REPO": str(REPO),
            "VARAHI_CONFIG": str(Path(config_path).resolve()),
            "VARAHI_OUT": str(out_dir),
            "VARAHI_RESULT": str(result),
        }
        proc = subprocess.run([freecadcmd(), "-c", f"exec(open({str(script)!r}).read())"], env=env, capture_output=True, text=True, timeout=timeout)
        if not result.exists():
            tail = "\n".join((proc.stdout + proc.stderr).strip().splitlines()[-15:])
            raise RuntimeError(f"freecadcmd export failed (exit {proc.returncode}):\n{tail}")
        return json.loads(result.read_text())
