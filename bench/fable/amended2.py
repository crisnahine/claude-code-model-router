"""amended2.py STEP: a step of the frozen code/ with the ceilings of AMENDMENT-1.md and AMENDMENT-2.md and nothing else changed. Its workers go through this file too."""
import json, os, runpy, subprocess, sys
from pathlib import Path

ME = Path(__file__).resolve()
CODE = Path(os.environ.get("REAL_AMENDS") or ME.parent / "code")
sys.path.insert(0, str(CODE))
import conf

conf.CEILING["main"], conf.CEILING["again"], conf.TOTAL = 1100, 480, 1594


class Popen(subprocess.Popen):
    def __init__(self, cmd, *a, **k):
        if isinstance(cmd, list) and str(CODE / "step.py") in cmd:
            cmd = [str(ME) if c == str(CODE / "step.py") else c for c in cmd]
        super().__init__(cmd, *a, **k)


subprocess.Popen = Popen
sys.argv = [str(CODE / "step.py"), *sys.argv[1:]]
runpy.run_path(str(CODE / ("read.py" if sys.argv[1:] == ["read"] else "step.py")), run_name="__main__")
