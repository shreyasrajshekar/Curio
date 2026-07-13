# Curio ⚡

**Curio** is a clean, native Windows desktop application designed to automatically build and organize your Obsidian knowledge vault. 

It processes learning materials (textbooks, research papers, web articles, Word documents, and raw text) and uses the Gemini API to extract atomic, interconnected concepts, writing them directly into your vault as regular Markdown files.

---

## Key Features

- **Atomic Note Generation**: Generates concise, structured notes (10–20 lines) for individual concepts rather than long essays or giant summaries.
- **Incremental Merging**: If a concept already exists, Curio merges new facts and links intelligently into the existing note without deleting or overwriting your custom edits.
- **Fuzzy Duplicate Resolution**: Detects naming conflicts (e.g., *Self Attention* vs. *Attention*). If auto-merge is disabled, it displays a conflict popup letting you choose to merge, keep them separate, or skip the concept.
- **Broad File Support**:
  - **PDFs**: Parses page-by-page and chunks texts into multi-page sections (perfect for textbooks).
  - **DOCX**: Extracts paragraph contents from Word documents.
  - **Web Articles**: Scrapes clean text content while discarding advertisements and page boilerplate.
  - **Raw Text**: Pastes transcripts, transcripts, or notes directly.
- **Obsidian-Style Clean UI**: Designed to look like a standard, human-designed productivity app with a light Obsidian-inspired theme (zinc grays and signature purple brand accents).
- **Console-Free & Self-Contained**: Compiles into a single standalone `.exe` with no terminal window trailing behind.

---

## Getting Started

### 1. Running from Source
Ensure you have Python 3.12+ (tested fully on Python 3.14) installed on your system.

Clone this repository, install the dependencies, and run:
```powershell
pip install -r requirements.txt
python src/main.py
```

### 2. Configuration on Launch
On first startup, click **Settings (⚙)** in the sidebar to configure:
1. **Gemini API Key**: Grab one for free from [Google AI Studio](https://aistudio.google.com).
2. **Obsidian Vault Path**: The absolute path to your Obsidian vault directory.
3. **Behavior Settings**: Toggle auto-linking and duplicate auto-merging.
4. **Template Structure**: Edit the default template containing `{concept}`, `{definition}`, `{key_points}`, `{example}`, and `{related}` variables.

---

## Packaging & Building

Curio uses `cx_Freeze` to bundle everything into a standalone executable suitable for distribution.

### 1. Compile the Standalone App
To clean old builds and compile the fresh application directory, run:
```powershell
python build.py
```
This compiles the code and places all binaries, DLLs, and CustomTkinter theme assets under:
`build/exe.win-amd64-3.14/`

You can run `Curio.exe` directly from that directory.

### 2. Compile the Windows Installer
If you want to package Curio into a single wizard setup file:
1. Install **Inno Setup 6** from [jrsoftware.org](https://jrsoftware.org/isdl.php).
2. Open `installer/curio_installer.iss` in the Inno Setup Compiler.
3. Press **F9** to compile.
4. The output installer `CurioSetup.exe` will be created inside the `dist/` directory.

---

## Project Structure

```
Curio/
├── assets/                     # Application branding & icons
├── src/                        # Python codebase (UI, vault, AI, importers)
├── tests/                      # Core unit tests (all 16 tests passing)
├── installer/                  # Inno Setup compilation script
├── requirements.txt            # Package list
├── build.py                    # High-level build launcher
├── setup.py                    # cx_Freeze script config
├── curio.py                    # Root entry point
└── .gitignore                  # Prevents committing vault files & API keys
```

---

## License

This project is open-source and free to distribute. Protect your `.knowledge_curator_config.json` configuration file as it contains your private API keys.
