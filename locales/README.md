# FRED locale files

Each `*.json` file contains one UI language pack for FRED. Keys must match the English locale (`en-US.json`).

To update a translation:

1. Edit the appropriate JSON file.
2. Keep placeholders such as `{path}`, `{total}`, `{cands}`, `{ver}`, `{ok}`, and `{fail}` unchanged.
3. Run `python -m pytest tests -v` after editing.

The application loads these files at startup from the `locales/` directory. PyInstaller packaging includes them through `FRED.spec`.
