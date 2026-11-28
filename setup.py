"""
setup.py — cx_Freeze build script for Curio
Run:   python setup.py build
Output: build/exe.win-amd64-3.14/
"""
import sys
import os
from cx_Freeze import setup, Executable

ROOT = os.path.dirname(os.path.abspath(__file__))

# Packages to explicitly include
PACKAGES = [
    "tkinter",
    "customtkinter",
    "darkdetect",
    "PIL",
    "pypdf",
    "docx",
    "lxml",
    "youtube_transcript_api",
    "bs4",
    "requests",
    "google",
    "google.genai",
    "google.auth",
    "pydantic",
    "pydantic_core",
    "httpx",
    "httpcore",
    "certifi",
    "charset_normalizer",
    "idna",
    "urllib3",
    "websockets",
    "anyio",
    "sniffio",
    "difflib",
    "json",
    "threading",
    "queue",
]

# Files/folders to copy alongside the executable
INCLUDE_FILES = [
    ("assets", "assets"),   # Logo, icon
    ("src", "src"),         # Source modules (for imports)
]

BUILD_EXE_OPTIONS = {
    "packages": PACKAGES,
    "excludes": [
        "matplotlib", "numpy", "scipy", "pandas",
        "IPython", "jupyter", "notebook", "streamlit",
        "tensorflow", "torch", "sklearn",
        "test", "unittest",
    ],
    "include_files": INCLUDE_FILES,
    "include_msvcr": True,
    "optimize": 1,
}

# On Windows use "gui" base to suppress the console window
BASE = "gui" if sys.platform == "win32" else None

setup(
    name="Curio",
    version="1.0.0",
    description="Curio — AI Knowledge Curator for Obsidian",
    author="Shreyas Rajshekar",
    options={"build_exe": BUILD_EXE_OPTIONS},
    executables=[
        Executable(
            script=os.path.join(ROOT, "curio.py"),
            base=BASE,
            icon=os.path.join(ROOT, "assets", "curio.ico"),
            target_name="Curio.exe",
            shortcut_name="Curio",
            shortcut_dir="DesktopFolder",
            copyright="Curio 2026",
        )
    ],
)
