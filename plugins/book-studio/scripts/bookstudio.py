"""Run the engine shipped with this plugin, without pip or a global CLI."""
import os
import sys
from pathlib import Path


def _newer_python():
    # Hosts start this with whatever "python3" they find first; on macOS that is often the stock 3.9.
    import shutil
    if os.name == "nt":
        launcher = shutil.which("py")
        return [launcher, "-3"] if launcher else None
    extra = ["/opt/homebrew/bin", "/usr/local/bin", "/Library/Frameworks/Python.framework/Versions/Current/bin"]
    search = os.pathsep.join([os.environ.get("PATH", "")] + extra)
    for minor in range(20, 10, -1):
        found = shutil.which("python3.%d" % minor, path=search)
        if found:
            return [found]
    return None


if sys.version_info < (3, 11):
    newer = None if os.environ.get("BOOKSTUDIO_REEXEC") else _newer_python()
    if newer:
        os.environ["BOOKSTUDIO_REEXEC"] = "1"  # one hop only: a still-old interpreter stops with the message below
        command = newer + [str(Path(__file__).resolve())] + sys.argv[1:]
        if os.name == "nt":
            import subprocess
            raise SystemExit(subprocess.call(command))
        os.execv(command[0], command)
    raise SystemExit(
        "Book Studio requires Python 3.11 or newer; this is Python %d.%d. "
        "Run the same command with a newer Python (python3.13, python3.12, or py -3 on Windows), "
        "or install one from https://www.python.org/downloads/ first." % sys.version_info[:2]
    )
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "runtime"))
from bookstudio.cli import main
if __name__ == "__main__":
    raise SystemExit(main())
