# Safety Model — FRED

FRED deletes folders, so its default behavior is intentionally conservative. This document describes the safety rules used by the application.

---

## Default deletion behavior

By default, FRED:

- Moves folders to the Recycle Bin when `send2trash` is available.
- Preserves the selected scan root, even if the entire selected root is empty.
- Does not treat 0-byte files as empty.
- Records scan errors in the session log and does not treat unreadable folders as empty.
- Requires a preview and user confirmation before deletion.

Permanent deletion is available, but it is opt-in and shows an extra warning before execution.

---

## What FRED deletes

FRED deletes folder subtrees that meet all of these conditions:

1. The subtree contains no real files.
2. The subtree contains no non-empty child folder.
3. The subtree is not protected by a global rule or manual protection rule.
4. The subtree is not a symlink, reparse point, or path that cannot be safely verified.
5. The subtree is still empty during the final pre-deletion validation.

FRED tries to delete the highest removable folder in each empty branch. This is the root-chop behavior.

---

## Files treated as empty-folder noise

FRED can treat files matching configured wildcard patterns as empty-folder noise. Default patterns are:

```text
*.tmp
desktop.ini
Thumbs.db
.DS_Store
```

If a folder contains only folders and ignored files, FRED may classify it as empty. Those ignored files are removed together with the parent folder if the parent folder is deleted.

0-byte files are handled separately. The option **Treat 0-byte files as empty** is off by default. When enabled, folders containing only 0-byte files may be treated as empty.

---

## Selected root deletion

The selected scan root is preserved by default. For example, if you scan:

```text
C:\Work\EmptyRoot
```

and the whole tree is empty, FRED will normally delete empty child branches but keep `EmptyRoot` itself.

If **Delete selected root folder if it is completely empty** is enabled, FRED may delete the selected root when the entire selected root is empty.

---

## Pre-deletion validation

Before deleting a candidate, FRED re-checks that candidate on disk. If anything has changed since the scan, FRED skips the candidate.

A candidate is skipped if it:

- Became non-empty.
- Contains a real file.
- Contains a protected child.
- Cannot be read or safely verified.
- Became a symlink or reparse point.
- Is no longer under one of the selected scan roots.

This protects against race conditions, such as another program creating a file inside a folder after the preview was generated.

---

## Protected folders

The following names are skipped by default:

```text
System Volume Information
RECYCLER
Papierkorb
Recycled
NtUninstall
$RECYCLE.BIN
GAC_MSIL
```

You can add more protected folder-name rules in Settings. You can also right-click folders in the tree to protect or unprotect specific paths.

Manual protection uses nearest-rule-wins behavior: a child folder inherits protection from its nearest protected parent unless a more-specific unprotect rule exists.

---

## Scan errors

FRED records scan errors in the session log by default. It does not interrupt long scans with repeated pop-up dialogs for every inaccessible path. The scan summary still includes the total number of scan errors.

A scan error is treated conservatively. If FRED cannot read or safely verify a folder, that folder is marked as unsafe and is **not** treated as an empty-folder deletion candidate. Any parent folder containing an unsafe child is also blocked from being considered empty.

Stopping a scan is expected control flow, not a filesystem error. FRED records a clean "scan stopped" entry instead of logging one warning for every parent directory that was unwound during cancellation.

---

## Symlinks, reparse points, and special paths

FRED does not follow symlinks or Windows reparse points. A folder containing such entries is treated conservatively and is not deleted as an empty folder.

Use extra care when scanning network drives, synchronized cloud folders, mounted volumes, development toolchains, or system-managed directories.

---

## Stopping an active deletion

When deletion is running, the **Stop** button requests a cooperative stop. FRED does not interrupt the operating system while a single `send2trash` or `rmtree` operation is already in progress. The current folder operation is allowed to finish, then any remaining candidates are left untouched and FRED re-scans the remaining roots. FRED records the deletion start time, finish/stop time, elapsed time, success count, failure count, and unprocessed count in the session log.

## Recommended safe workflow

1. Use Recycle Bin mode first.
2. Scan a small test folder before scanning important data.
3. Review the after-deletion tree.
4. Open the Preview report and read the candidate list.
5. Protect any folder you are unsure about.
6. Use permanent deletion only when you are confident.

---

## Reporting safety issues

If you find a bug that could cause unintended deletion, please report it immediately:

- Email: wangsh@vt.edu
- GitHub Issues: https://github.com/dogs1231992/Fast-Remove-Empty-Directories/issues

Include the FRED version, Windows version, reproduction steps, and the relevant session log from `%LOCALAPPDATA%\FRED\Logs\`.
