# Contributing to FRED

Thank you for helping improve FRED. Contributions are welcome in the form of bug reports, feature requests, documentation improvements, translations, tests, and code.

---

## Development setup

Python 3.10+ is recommended.

```bash
python -m pip install -r requirements-dev.txt
python FRED.py
```

FRED is currently distributed as a single-file Tkinter application (`FRED.py`). Please keep UI strings in `locales/*.json` rather than hardcoding new text in the Python source.

---

## Required checks

Before opening a pull request, run:

```bash
python -m py_compile FRED.py
python -m pyflakes FRED.py tests
python -m pytest tests -v
```

The test suite is intended to catch safety regressions, scanner behavior changes, preview report bugs, layout regressions, locale mismatches, and packaging assumptions.

---

## Bug reports

Use **About → Report a Bug** in the application or open a GitHub Issue.

Please include:

- FRED version.
- Windows version.
- How you ran FRED: EXE or Python source.
- Delete mode: Recycle Bin or permanent delete.
- Exact steps to reproduce.
- Expected behavior.
- Actual behavior.
- Relevant session log from `%LOCALAPPDATA%\FRED\Logs\`.
- Screenshot if the issue is visual.

---

## Feature requests

Open a GitHub Issue and describe:

- The problem or workflow you are trying to improve.
- Why the current behavior is insufficient.
- The proposed behavior.
- Any safety implications for deletion logic.

Features that affect deletion rules should include tests.

---

## Translation updates

Language packs are stored in `locales/*.json`.

When editing translations:

1. Keep every key present in `en-US.json`.
2. Preserve placeholders such as `{path}`, `{total}`, `{cands}`, `{ver}`, `{ok}`, and `{fail}`.
3. Run `python -m pytest tests -v`.

Supported language codes:

```text
en-US, zh-TW, zh-CN, ja-JP, ko-KR, es-ES, fr-FR, de-DE, pt-BR, ru-RU, th-TH, id-ID, ar-SA
```

---

## Code guidelines

- Keep deletion behavior conservative.
- Do not delete anything without preview and confirmation.
- Keep scan-affecting UI settings synchronized with scanner behavior.
- Keep filesystem operations out of the UI thread.
- Apply UI updates through the existing queue/main-thread pattern.
- Add or update tests for scanner, deletion, layout, and preview-report changes.
- Avoid new mandatory dependencies unless there is a strong reason.

---

## Building the EXE

On Windows:

```bat
build_exe.bat
```

The build helper writes:

```text
release\FRED.exe
release\FRED.exe.sha256
release\FRED.exe.sha512
release\CHECKSUMS.txt
```

It also removes intermediate `build\` and `dist\` output. If you run PyInstaller directly, generate and publish checksums for the exact executable you upload.

Direct PyInstaller build:

```bash
python -m PyInstaller FRED.spec --clean --noconfirm
```

---

## License

By contributing, you agree that your contribution is licensed under the MIT License.
