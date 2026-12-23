import os
from pathlib import Path
import subprocess
import sys


def main() -> int:
    frozen = getattr(sys, "frozen", False)
    root = Path(sys.executable if frozen else __file__).resolve().parent
    bundled_python = root / ("python/python.exe" if os.name == "nt" else "python/bin/python3")
    if bundled_python.is_file():
        interpreter = bundled_python
    elif frozen:
        interpreter = "python" if os.name == "nt" else "python3"
    else:
        interpreter = sys.executable

    options = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" and frozen else {}
    return subprocess.call([interpreter, "Game Engine 3.py", *sys.argv[1:]], cwd=root, **options)


if __name__ == "__main__":
    sys.exit(main())
