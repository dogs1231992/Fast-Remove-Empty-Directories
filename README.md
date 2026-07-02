# FRED — Fast Remove Empty Directories

[![Version](https://img.shields.io/badge/version-v1.2026.07.01-blue)](https://github.com/dogs1231992/Fast-Remove-Empty-Directories/releases)
[![Test](https://github.com/dogs1231992/Fast-Remove-Empty-Directories/actions/workflows/test.yml/badge.svg)](https://github.com/dogs1231992/Fast-Remove-Empty-Directories/actions/workflows/test.yml)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Platform](https://img.shields.io/badge/platform-Windows-lightgrey)](https://github.com/dogs1231992/Fast-Remove-Empty-Directories)

<p align="center">
  <img src="assets/fred_logo.png" alt="FRED logo" width="150">
</p>

**FRED** is a Windows desktop utility for finding and removing empty directory trees with a conservative preview-first workflow.

The core idea is **root-chop deletion**: instead of deleting every empty leaf folder one by one, FRED finds the highest-level folder whose entire subtree is empty and removes that subtree in one operation. This is especially useful for deeply nested build folders, cache folders, temporary export trees, Python virtual-environment leftovers, and project directories that accumulate many empty branches.

FRED is an independent open-source project and is not affiliated with Microsoft.

---

## Screenshots

### Main window

![FRED main window](assets/screenshot-main.png)

### Preview-before-delete report

![FRED preview deletion window](assets/screenshot-preview.png)

### Right-click protection workflow

![FRED manual protection workflow](assets/screenshot-protection.png)

---

## How FRED works

A conventional empty-directory cleaner usually deletes from the bottom up:

```text
root/
└─ a/
   └─ b/
      └─ c/
         └─ d/
```

If all folders are empty, bottom-up deletion can require one delete operation per level. FRED instead finds the highest removable empty branch and deletes that branch directly:

| Strategy | What gets deleted | Delete operations |
|---|---|---:|
| Bottom-up cleaner | `d`, then `c`, then `b`, then `a` | 4 |
| **FRED root-chop** | `a` as one empty subtree | **1** |

FRED deliberately keeps the physical deletion step sequential. The speed advantage comes from reducing the number of delete operations, not from parallelizing disk I/O.

---

## Safety model

FRED is designed around a conservative safety model:

- **Preview first:** the Delete button always opens a preview report. Nothing is removed until you confirm.
- **Recycle Bin by default:** folders are moved to the Recycle Bin when `send2trash` is available.
- **Permanent delete is opt-in:** permanent deletion shows an additional warning before execution.
- **Pre-deletion validation:** every candidate is rechecked immediately before deletion. If it is no longer empty, cannot be verified, became protected, or contains real files, FRED skips it.
- **Selected roots are preserved by default:** the folder you choose as a scan root is not deleted unless you explicitly enable root deletion.
- **Ignore rules are explicit:** files such as `desktop.ini`, `Thumbs.db`, `.DS_Store`, and `*.tmp` can be treated as empty-folder noise. Zero-byte files are **not** treated as empty by default.
- **Manual protection:** right-click a folder to protect it. Child folders inherit the nearest protection rule unless a more-specific override is applied.
- **Scan errors are conservative:** inaccessible or unsafe folders are logged and are not treated as empty deletion candidates.

See [SAFETY.md](SAFETY.md) for details.

---

## Features

### Scanning and deletion

- Root-chop empty-subtree detection.
- Multi-root scanning by drag-and-drop or path input.
- Mixed drag-and-drop handling: if folders and files are dropped together, files are ignored and folders are scanned.
- Optional deletion of a selected root folder when that root is completely empty.
- Optional re-scan before Preview/Delete, enabled by default.
- Always scans through the selected folder trees so partially scanned folders are not mistaken for empty candidates.
- Recycle Bin mode and permanent deletion mode.
- Live deletion progress with a cooperative Stop button; the current folder operation finishes, then remaining candidates are skipped.
- Deletion start, completion, success/failure counts, and elapsed time are recorded in the session log.

### User interface

- Dual tree view: original structure and simulated structure after deletion.
- Candidate folders highlighted in red.
- Full-structure toggle for switching between focused and complete tree views.
- Expand all / Collapse all controls.
- Scrollable settings panel for small windows.
- Persistent window geometry and pane ratios.
- Session log panel with copy/select-all support.
- 13 UI languages in external JSON language packs.

### Settings and logging

- Settings are saved locally to `%APPDATA%\FRED\settings.json`.
- Session logs are written to `%LOCALAPPDATA%\FRED\Logs\`.
- One log file is created per application session and appended throughout that run.
- Scan-affecting settings automatically trigger a re-scan when appropriate.
- Text-based rule editors re-scan on Enter, Save settings, or effective rule deletion; normal typing does not re-scan every character.

---

## Quick start

1. Run `FRED.exe`, or run from source with `python FRED.py`.
2. Choose a folder with **Browse**, paste one or more paths, or drag one or more folders into the window.
3. Click **Scan** if the scan does not start automatically.
4. Review the original tree and the after-deletion tree.
5. Optionally right-click folders to protect or unprotect them.
6. Click **Preview** or **Delete** to open the deletion report.
7. Confirm only after the report matches what you expect.

For important data, test first with Recycle Bin mode and avoid permanent deletion until you trust the configuration.

---

## Download verification

For the official `v1.2026.07.01` Windows release asset, use **SHA-256** as the primary verification hash:

```text
FRED.exe
SHA-256: 99578ded3be90638dd04f301625a066cadc306adbff278d4d8a901773fe25219
```

PowerShell verification:

```powershell
Get-FileHash .\FRED.exe -Algorithm SHA256
```

The expected value is also provided in the GitHub Release assets as `CHECKSUMS.txt` and `FRED.exe.sha256`. SHA-512 is provided as an additional checksum in `FRED.exe.sha512` and `CHECKSUMS.txt`.

If you rebuild `FRED.exe` locally, the checksum may differ because PyInstaller builds can include environment-specific metadata. Verify downloaded release assets against the checksum published with the same GitHub Release.

---

## Running from source

FRED is a single-file Tkinter application. Python 3.10+ is recommended.

```bash
python -m pip install -r requirements.txt
python FRED.py
```

Runtime dependencies are optional:

| Package | Purpose | Behavior if missing |
|---|---|---|
| `send2trash` | Move deleted folders to the Recycle Bin | Recycle Bin mode is unavailable |
| `tkinterdnd2` | Drag-and-drop support | Browse/path input still works |

---

## Building the Windows EXE

Use the included build script on Windows:

```bat
build_exe.bat
```

Or run PyInstaller directly:

```bash
python -m pip install -r requirements-dev.txt
python -m PyInstaller FRED.spec --clean --noconfirm
```

Build output:

```text
release\FRED.exe
release\FRED.exe.sha256
release\FRED.exe.sha512
release\CHECKSUMS.txt
```

`build_exe.bat` moves the generated executable into `release\`, writes SHA-256 and SHA-512 checksum files, and removes intermediate PyInstaller output folders such as `build\` and `dist\`. `FRED.spec` includes locale files, assets, the Windows icon, and version metadata.

The `release/` folder is intentionally ignored by Git. Do not commit the generated EXE or checksum files to the source repository; upload them to the GitHub Release assets instead.

---

## Testing and code quality

```bash
python -m py_compile FRED.py
python -m pyflakes FRED.py tests
python -m pytest tests -v
```

The test suite covers scanner behavior, scan cancellation, multi-root scans, root deletion, preview reports, protection overrides, validation safety, live deletion progress, elapsed-time logging, UI/static regressions, layout behavior, locale loading, settings re-scan behavior, and packaging-related static checks.

GitHub Actions runs the same compile, lint, and test checks on Windows.

---

## Data locations

| Data | Location |
|---|---|
| Settings | `%APPDATA%\FRED\settings.json` |
| Session logs | `%LOCALAPPDATA%\FRED\Logs\` |

Menu shortcuts are available under **Tools**:

- **Open settings folder**
- **Open log folder**

---

## Repository layout

```text
.github/                 GitHub Actions workflows and issue templates
assets/                  Logo, icon, and README screenshots
locales/                 External UI language packs
tests/                  Automated tests for scanner, UI regressions, and safety behavior
FRED.py                  Main application source code
FRED.spec                PyInstaller build specification
build_exe.bat            Windows build helper; writes release\FRED.exe, checksum files, and cleans build/dist outputs
VERSION.json             Update-check metadata
version_info.txt         Windows EXE version metadata
requirements.txt         Runtime dependencies
requirements-dev.txt     Build/test/lint dependencies
README.md                Project overview and usage guide
SAFETY.md                Deletion safety model
PRIVACY.md               Local data and network behavior
SUPPORT.md               Support and troubleshooting
CONTRIBUTING.md          Contribution guide
CHANGELOG.md             Release history
LICENSE                  MIT License
```

---

## Supported languages

FRED currently includes 13 language packs:

English, Traditional Chinese, Simplified Chinese, Japanese, Korean, Spanish, French, German, Brazilian Portuguese, Russian, Thai, Indonesian, and Arabic.

Translations are stored in `locales/*.json`. Corrections and improvements are welcome.

---

## Privacy

FRED runs locally. It does not upload scanned folder paths, file names, settings, or logs.

The only built-in network request is an optional startup version check against the repository `VERSION.json`. See [PRIVACY.md](PRIVACY.md) for details.

---

## Reporting bugs

Use **About → Report a Bug** in the application, or open a GitHub Issue. Include:

- FRED version.
- Windows version.
- How you ran FRED: EXE or Python source.
- Steps to reproduce.
- Relevant session log from `%LOCALAPPDATA%\FRED\Logs\`.
- Screenshot, if the issue is visual.

---

## Links

- GitHub repository: https://github.com/dogs1231992/Fast-Remove-Empty-Directories
- GitHub Releases: https://github.com/dogs1231992/Fast-Remove-Empty-Directories/releases
- GitHub Sponsors: https://github.com/sponsors/dogs1231992
- Buy Me a Coffee: https://buymeacoffee.com/dogs1231992
- Author / bug reports: wangsh@vt.edu

---

## License

FRED is released under the [MIT License](LICENSE).
