#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Compila o launcher (iniciar.py) em um unico .exe com icone e metadados."""
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets"
NAME = "Disgaea3Launcher"
ICON = ASSETS / "disgaea3.ico"
ICON_PNG = ASSETS / "launcher_icon.png"
VERSION_FILE = ASSETS / "launcher_version.txt"
WORK = ROOT / "_build"
DIST = ROOT / "dist"


def main():
    for required in (ROOT / "iniciar.py", ICON, ICON_PNG, VERSION_FILE):
        if not required.is_file():
            raise SystemExit(f"arquivo ausente: {required}")
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        raise SystemExit("PyInstaller nao instalado. Execute: python -m pip install pyinstaller")
    if WORK.exists():
        shutil.rmtree(WORK)
    if DIST.exists():
        shutil.rmtree(DIST)
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean", "--onefile", "--windowed",
        "--name", NAME,
        "--icon", str(ICON),
        "--version-file", str(VERSION_FILE),
        "--hidden-import", "launcher_d2",
        "--add-data", f"{ROOT / 'launcher_d2.py'};.",
        "--add-data", f"{ICON};assets",
        "--add-data", f"{ICON_PNG};assets",
        "--add-data", f"{ROOT / 'novidades.json'};.",
        "--distpath", str(DIST),
        "--workpath", str(WORK),
        "--specpath", str(WORK),
        str(ROOT / "iniciar.py"),
    ]
    print(" ".join(cmd))
    subprocess.run(cmd, cwd=str(ROOT), check=True)
    built = DIST / f"{NAME}.exe"
    target = ROOT / f"{NAME}.exe"
    shutil.copy2(built, target)
    print(f"OK: {target} ({target.stat().st_size / (1024 * 1024):.1f} MB)")


if __name__ == "__main__":
    main()