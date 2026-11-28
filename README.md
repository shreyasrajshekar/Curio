<div align="center">

<img src="assets/logo.png" alt="Curio" width="110">

# Curio

**Drop in a PDF, a web article or a YouTube video. Get atomic, linked notes in your Obsidian vault.**

[![Download for Windows](https://img.shields.io/badge/Download-Windows%20installer-8b5cf6?style=for-the-badge&logo=windows)](https://github.com/shreyasrajshekar/Curio/releases/latest/download/CurioSetup.exe)

[![tests](https://github.com/shreyasrajshekar/Curio/actions/workflows/ci.yml/badge.svg)](https://github.com/shreyasrajshekar/Curio/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Platform: Windows](https://img.shields.io/badge/platform-Windows-lightgrey)
[![Downloads](https://img.shields.io/github/downloads/shreyasrajshekar/Curio/total)](https://github.com/shreyasrajshekar/Curio/releases)

<img src="docs/demo.gif" alt="Curio turning pasted text into linked Obsidian notes" width="820">

</div>

Curio reads your learning material and turns it into small, single-concept Markdown notes with `[[wikilinks]]` between them, written straight into your Obsidian vault. Notes are plain `.md` files. No lock-in and no sync service, and merges are instructed to preserve your own edits.

Instead of one giant summary per document, you get a growing **knowledge graph**:

<div align="center">
<img src="docs/graph.png" alt="Link graph of the notes Curio generated from one paragraph of ML text" width="620"><br>
<sub>Real output: 9 notes and 31 links generated from a single pasted paragraph (see <a href="examples/sample-vault">examples/sample-vault</a>). Grey nodes are concepts linked but not yet written.</sub>
</div>

## Why Curio

| | Asking a chatbot to "summarize this" | **Curio** |
|---|---|---|
| Output | One long answer you have to copy and paste | One focused note per concept, filed in the right folder |
| Second PDF on the same topic | Starts from scratch | **Merges** new facts into the existing note, keeping your edits |
| Naming | "Self Attention" vs "Attention" vs "Attention Mechanism" | Fuzzy duplicate detection, with a prompt when it isn't sure |
| Linking | None | Related concepts become `[[wikilinks]]` so the graph view fills in |
| Where it lives | A chat history | Plain Markdown in your vault |

## What it does

- **Atomic notes.** Each concept gets a definition, 3 to 5 key points, a short example and links to related concepts, from a template you can edit.
- **Incremental merging.** Import another source about the same topic and Curio updates the existing note instead of duplicating it.
- **Duplicate resolution.** Near-duplicates are detected. Choose merge, keep separate or skip, or switch on auto-merge.
- **Many sources**
  - **PDF**: parsed in multi-page chunks, so full textbooks work
  - **Folder**: batch-import a folder of `.pdf`, `.docx`, `.md` and `.txt`
  - **DOCX**
  - **Web articles**: boilerplate and ads stripped
  - **YouTube**: uses captions, or falls back to transcribing the audio
  - **Pasted text**
- **Resilient.** A queue processes imports in the background. Rate limits and "model overloaded" errors from the free Gemini tier are retried automatically with backoff.
- **Native desktop app.** Fast, light UI with a live log and per-import progress.

<div align="center">
<img src="docs/screenshot.png" alt="Curio main window after an import" width="820">
</div>

## Install

### Windows installer (easiest)

1. Download **[CurioSetup.exe](https://github.com/shreyasrajshekar/Curio/releases/latest/download/CurioSetup.exe)** from the latest release.
2. Run it. Windows SmartScreen may warn about an unsigned app: choose **More info → Run anyway**. The code is all here, and you can build the installer yourself (below).
3. Open Curio → **Settings** and set your **Gemini API key** ([free from Google AI Studio](https://aistudio.google.com)) and your **Obsidian vault folder**.
4. Import something.

### From source

```powershell
git clone https://github.com/shreyasrajshekar/Curio.git
cd Curio
pip install -r requirements.txt
python src/main.py
```

Requires Python 3.11+ and Windows (the UI is built on CustomTkinter; Linux and macOS are on the roadmap).

## Privacy

- Your notes and vault stay on your machine.
- Text you import is sent to the **Gemini API** to extract concepts, so don't import anything you wouldn't send to Google's API.
- Your API key is stored in a local, git-ignored config file (`.knowledge_curator_config.json`). Never commit it.

## Settings

- **Vault path** and **default folders**, used to file notes into sensible places
- **Note template** with `{concept}`, `{definition}`, `{key_points}`, `{example}`, `{related}`
- **Auto-linking** and **auto-merge duplicates** toggles

## Roadmap

Contributions welcome, and these are the best places to start:

- [ ] Local models via Ollama, so no API key is needed and nothing leaves your machine
- [ ] Linux and macOS support
- [ ] Obsidian community plugin
- [ ] More importers: EPUB, PPTX, Notion export, Readwise
- [ ] Note template presets (Zettelkasten, Cornell, flashcard-ready)
- [ ] Spaced-repetition export (Anki)

Have an idea? [Open an issue](https://github.com/shreyasrajshekar/Curio/issues/new/choose).

## Building the installer

```powershell
python build.py          # builds build/exe.win-amd64-3.14/ with cx_Freeze
```

Then open `installer/curio_installer.iss` in [Inno Setup 6](https://jrsoftware.org/isdl.php) and press **F9**. This produces `dist/CurioSetup.exe`.

## Development

```bash
python -m unittest discover -s tests -v    # 18 tests, no API key needed
```

```
Curio/
├── src/
│   ├── ai.py          # Gemini client: structured extraction, duplicate checks, retry/backoff
│   ├── importers.py   # PDF, DOCX, web, YouTube
│   ├── vault.py       # Vault indexing, fuzzy matching, safe note writes
│   ├── utils.py       # Background queue worker, stats, logging
│   ├── ui.py          # CustomTkinter interface
│   └── config.py      # Settings and note template
├── tests/
├── examples/sample-vault/   # Real generated output
└── installer/               # Inno Setup script
```

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE). If Curio saves you time, a ⭐ helps other Obsidian users find it.
