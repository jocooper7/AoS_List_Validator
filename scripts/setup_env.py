"""Create .venv and install the package with dev extras. Works on Windows and Linux.

Usage (PowerShell, from the repo root):
    python scripts\\setup_env.py
"""

import subprocess
import sys
import venv
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
VENV_DIR = REPO_ROOT / ".venv"
REQUIRED = (3, 13)


def venv_python(venv_dir: Path) -> Path:
    if sys.platform == "win32":
        return venv_dir / "Scripts" / "python.exe"
    return venv_dir / "bin" / "python"


def main() -> int:
    if sys.version_info[:2] < REQUIRED:
        print(f"Python {REQUIRED[0]}.{REQUIRED[1]}+ required, found {sys.version.split()[0]}")
        return 1
    if not VENV_DIR.exists():
        print(f"Creating {VENV_DIR}")
        venv.create(VENV_DIR, with_pip=True)
    py = str(venv_python(VENV_DIR))
    subprocess.run([py, "-m", "pip", "install", "--upgrade", "pip"], check=True)
    subprocess.run([py, "-m", "pip", "install", "-e", ".[dev]"], cwd=REPO_ROOT, check=True)
    print("Done. Activate with: .\\.venv\\Scripts\\Activate.ps1")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
