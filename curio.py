"""
curio.py — Root entry point for PyInstaller and direct execution.
Run:   python curio.py
Build: pyinstaller curio.spec
"""
import sys
import os

# Ensure the project root is on sys.path when running as a script
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.main import main

if __name__ == "__main__":
    main()
