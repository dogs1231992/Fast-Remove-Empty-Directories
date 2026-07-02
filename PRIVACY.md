# Privacy Policy — FRED

FRED is a local Windows desktop utility. It does not upload scanned paths, file names, settings, or logs.

---

## Local data FRED accesses

| Data | Purpose | Stored? | Sent externally? |
|---|---|---|---|
| Selected scan paths | Build the scan tree and find empty folders | Current session only | No |
| Folder names and structure | Display original/after-deletion trees | Current session only | No |
| Settings | Persist user preferences | `%APPDATA%\FRED\settings.json` | No |
| Window geometry and pane ratios | Restore the UI layout | `%APPDATA%\FRED\settings.json` | No |
| Session logs | Troubleshooting and deletion audit trail | `%LOCALAPPDATA%\FRED\Logs\` | No |

---

## Session logs

FRED creates one timestamped log file per application session. The log is stored locally under:

```text
%LOCALAPPDATA%\FRED\Logs\
```

A session log may contain:

- Timestamps.
- Scanned root paths.
- Candidate counts.
- Deleted, skipped, protected, and unprotected paths.
- Error messages and traceback text when an error occurs.

FRED never uploads log files. If you use **About → Report a Bug**, FRED opens a draft email with recent log text and the saved log path. You decide whether to send that email and whether to attach the full log file.

---

## Settings file

FRED stores settings at:

```text
%APPDATA%\FRED\settings.json
```

This file may include configured ignore patterns, protected folder-name rules, manually protected paths, language preference, deletion mode, window size, and pane ratios.

---

## Network access

FRED performs a startup version check against the repository metadata file:

```text
https://raw.githubusercontent.com/dogs1231992/Fast-Remove-Empty-Directories/main/VERSION.json
```

This is a standard HTTPS GET request. No folder paths, file names, settings, logs, analytics, telemetry, or personal data are included in the request.

If the request fails, FRED silently continues. There is no retry loop.

---

## Third-party packages

FRED can use these optional packages:

| Package | Purpose | Network behavior |
|---|---|---|
| `send2trash` | Move folders to the Recycle Bin | No network access |
| `tkinterdnd2` | Drag-and-drop support | No network access |

---

## Contact

Privacy questions can be sent to: wangsh@vt.edu
