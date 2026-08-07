"""
build_exe.py
------------
Packages the POS system into a standalone Windows .exe using PyInstaller.
The resulting .exe runs WITHOUT Python installed on the machine.

Usage:
    1. Install PyInstaller:   pip install pyinstaller
    2. Run this script:       python build_exe.py
    3. Find the output in:    dist/JCorp_POS/JCorp_POS.exe

The entire dist/JCorp_POS/ folder is your portable app — zip it and share it.
"""

import subprocess
import sys
import os

# ── Config ────────────────────────────────────────────────────────────────────
APP_NAME    = "JCorp_POS"
ENTRY_POINT = "main.py"
ICON_FILE   = None          # set to "icon.ico" if you have one

# ── Build command ─────────────────────────────────────────────────────────────
cmd = [
    sys.executable, "-m", "PyInstaller",
    "--noconfirm",          # overwrite previous build without asking
    "--clean",              # clear cache before building
    "--onedir",             # one folder (faster startup than --onefile)
    "--windowed",           # no console window (GUI app)
    f"--name={APP_NAME}",
    # Include the database and receipts folder paths at runtime
    "--add-data", f"requirements.txt{os.pathsep}.",
]

if ICON_FILE and os.path.exists(ICON_FILE):
    cmd += ["--icon", ICON_FILE]

cmd.append(ENTRY_POINT)

print("=" * 60)
print(f"  Building {APP_NAME}.exe ...")
print("=" * 60)

result = subprocess.run(cmd, check=False)

if result.returncode == 0:
    print()
    print("=" * 60)
    print(f"  ✔  Build complete!")
    print(f"  📁  Output: dist/{APP_NAME}/{APP_NAME}.exe")
    print()
    print("  How to distribute:")
    print(f"  1. Zip the entire  dist/{APP_NAME}/  folder")
    print("  2. Send the zip to any Windows PC")
    print("  3. Unzip and double-click JCorp_POS.exe — no Python needed!")
    print("=" * 60)
else:
    print()
    print("  ✗  Build failed. Check the error above.")
    print("  Make sure PyInstaller is installed:  pip install pyinstaller")
