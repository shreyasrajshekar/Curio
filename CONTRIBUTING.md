# Contributing

Thanks for helping make Curio better. Small PRs are very welcome.

```bash
git clone https://github.com/shreyasrajshekar/Curio.git
cd Curio
pip install -r requirements.txt
python -m unittest discover -s tests -v   # tests need no API key
python src/main.py                        # run the app
```

Good first areas (see the Roadmap in the README): new importers (EPUB, PPTX, Markdown folders),
note template presets, Linux/macOS support for the UI, and an Ollama backend so no API key is needed.

Please keep notes atomic and never overwrite a user's own edits: that's Curio's core promise.
