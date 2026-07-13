# build.py — One-command build script for Curio
# Usage:  python build.py
#
# What it does:
#   1. Installs cx_Freeze if missing
#   2. Runs setup.py to build the compiled app
#   3. Prints next steps for creating the installer

import subprocess
import sys
import os
import shutil

ROOT = os.path.dirname(os.path.abspath(__file__))
BUILD_DIR = os.path.join(ROOT, "build", "exe.win-amd64-3.14")


def run(cmd, **kw):
    print(f"\n>>> {' '.join(cmd)}\n")
    result = subprocess.run(cmd, **kw)
    if result.returncode != 0:
        print(f"ERROR: Command failed with exit code {result.returncode}")
        sys.exit(result.returncode)


def install_cx_freeze():
    try:
        import cx_Freeze  # noqa: F401
        print("[OK] cx_Freeze already installed.")
    except ImportError:
        print("Installing cx_Freeze...")
        run([sys.executable, "-m", "pip", "install", "cx_freeze"])


def build():
    print("\n" + "="*52)
    print("  Curio — Build Script")
    print("="*52)

    # 1. Ensure cx_Freeze is available
    install_cx_freeze()

    # 2. Clean previous build artifacts
    build_path = os.path.join(ROOT, "build")
    if os.path.exists(build_path):
        print("Cleaning build/...")
        shutil.rmtree(build_path)

    # 3. Run cx_Freeze build
    run(
        [sys.executable, "setup.py", "build"],
        cwd=ROOT
    )

    # 4. Verify output
    exe = os.path.join(BUILD_DIR, "Curio.exe")
    if os.path.exists(exe):
        size_mb = os.path.getsize(exe) / (1024 * 1024)
        print(f"\n[OK] Build succeeded!")
        print(f"  App folder : build/exe.win-amd64-3.14/")
        print(f"  Executable : build/exe.win-amd64-3.14/Curio.exe  ({size_mb:.1f} MB)")
    else:
        print("[ERROR] Build may have failed — Curio.exe not found in build/exe.win-amd64-3.14/")
        sys.exit(1)

    print("""
----------------------------------------------
  OPTIONAL: Create a Windows Installer (.exe)
----------------------------------------------
  1. Install Inno Setup 6 from:
     https://jrsoftware.org/isdl.php

  2. Open installer/curio_installer.iss in
     Inno Setup Compiler and click Build (F9).

  3. The output installer will be created at:
     dist/CurioSetup.exe

  Anyone can run CurioSetup.exe to install
  Curio on their Windows PC.
----------------------------------------------
""")


if __name__ == "__main__":
    build()
