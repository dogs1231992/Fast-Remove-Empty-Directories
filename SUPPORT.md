# Support — FRED

## Where to get help

- GitHub Issues: https://github.com/dogs1231992/Fast-Remove-Empty-Directories/issues
- Email: wangsh@vt.edu
- In-app report: **About → Report a Bug**

When reporting a bug, include the FRED version, Windows version, run mode (EXE or Python source), reproduction steps, and the relevant session log from `%LOCALAPPDATA%\FRED\Logs\`.

---

## Common issues

### FRED shows 0 candidates even though I see empty folders

Check the scan settings:

- The selected root itself is preserved by default.
- A folder containing non-ignored files is not empty.
- 0-byte files are not treated as empty unless that option is enabled.
- Protected folder-name rules may exclude parts of the tree.

Click **Scan** again after changing settings, or use **Save settings** for rule-editor changes.

### Drag-and-drop does not work

Install `tkinterdnd2` when running from source:

```bash
python -m pip install tkinterdnd2
```

In the packaged EXE, drag-and-drop support is bundled. On Windows, drag-and-drop can be blocked if FRED is running as Administrator and Explorer is not.


### I stopped a scan and saw scan-stopped messages

Stopping a scan is normal. FRED treats user cancellation as expected control flow rather than a filesystem error. Cancellation details are written to the session log, and the scan should finish with a single stopped status instead of repeated pop-up warnings.

### A folder was skipped during deletion

FRED validates each candidate immediately before deletion. If the folder changed, became non-empty, became protected, or could not be safely verified, it is skipped and logged. This is intentional safety behavior.

### Recycle Bin mode is unavailable

Install `send2trash` when running from source:

```bash
python -m pip install send2trash
```

If `send2trash` is missing, only permanent deletion is available.

### The EXE triggers an antivirus warning

PyInstaller-packaged EXEs can sometimes trigger false positives. The source code is open, and you can build the executable yourself with:

```bat
build_exe.bat
```

For downloaded releases, verify `FRED.exe` with the SHA-256 value published in the GitHub Release notes or `CHECKSUMS.txt`.

### Settings look wrong after updating

FRED preserves existing settings in `%APPDATA%\FRED\settings.json`. Use **Reset to defaults** or delete that file to start from the current defaults.

### Stop does not interrupt the exact current folder instantly

During deletion, **Stop** is cooperative. It requests FRED to stop before the next candidate. The folder operation already in progress is allowed to finish because interrupting an operating-system delete/move halfway could leave an inconsistent state. The completion or stopped message includes elapsed time and deletion counts in the session log.

---

## Supporting the project

If FRED is useful to you:

- Star the GitHub repository.
- Report bugs with clear reproduction steps.
- Suggest features through GitHub Issues.
- Improve translations in `locales/*.json`.
- Sponsor development: https://github.com/sponsors/dogs1231992
- Buy Me a Coffee: https://buymeacoffee.com/dogs1231992
