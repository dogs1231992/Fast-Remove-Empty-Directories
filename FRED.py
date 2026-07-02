#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FRED — Fast Remove Empty Directories  v1.2026.07.01
====================================================
Author  : dogs1231992  (wangsh@vt.edu)
GitHub  : https://github.com/dogs1231992/Fast-Remove-Empty-Directories
Releases: https://github.com/dogs1231992/Fast-Remove-Empty-Directories/releases
Sponsors: https://github.com/sponsors/dogs1231992
BMC     : https://buymeacoffee.com/dogs1231992
License : MIT

執行：
  python FRED.py

依賴（選用）：
  pip install send2trash tkinterdnd2
"""
from __future__ import annotations
import ctypes, fnmatch, json, os, platform, queue, shutil, subprocess, sys, time
import threading, traceback, urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional
import tkinter as tk
from tkinter import filedialog, messagebox, ttk, scrolledtext

try:
    from send2trash import send2trash as _send2trash
    SEND2TRASH_AVAILABLE = True
except ImportError:
    _send2trash = None
    SEND2TRASH_AVAILABLE = False

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
    DND_AVAILABLE = True
    _BaseTk = TkinterDnD.Tk
except ImportError:
    DND_FILES = None
    DND_AVAILABLE = False
    _BaseTk = tk.Tk

import urllib.parse, datetime, webbrowser

# ── 常數 ──────────────────────────────────────────────────────────────────────
APP_NAME     = "Fast Remove Empty Directories"
APP_SHORT    = "FRED"
APP_VERSION  = "1.2026.07.01"
APP_AUTHOR   = "Shih-Han Wang"          # (1) 更新作者名
APP_HANDLE   = "dogs1231992"
APP_EMAIL    = "wangsh@vt.edu"
APP_GITHUB   = "https://github.com/dogs1231992/Fast-Remove-Empty-Directories"
APP_GITHUB_PROFILE = "https://github.com/dogs1231992"   # (1) 作者個人頁
APP_RELEASES = "https://github.com/dogs1231992/Fast-Remove-Empty-Directories/releases"
APP_SPONSORS = "https://github.com/sponsors/dogs1231992"
APP_BMC      = "https://buymeacoffee.com/dogs1231992"
# VERSION.json 的 raw URL（用於自動更新檢查）
VERSION_JSON_URL = (
    "https://raw.githubusercontent.com/dogs1231992/"
    "Fast-Remove-Empty-Directories/main/VERSION.json"
)

# 設定檔：%APPDATA%\FRED\settings.json
CONFIG_DIR  = Path(os.environ.get("APPDATA",  Path.home())) / "FRED"
CONFIG_FILE = CONFIG_DIR / "settings.json"

# Log 檔：%LOCALAPPDATA%\FRED\Logs\
LOG_DIR     = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "FRED" / "Logs"

DEFAULT_IGNORE_PATTERNS = ["*.tmp", "desktop.ini", "Thumbs.db", ".DS_Store"]
DEFAULT_PROTECTED_DIRS  = [
    "System Volume Information", "RECYCLER", "Papierkorb",
    "Recycled", "NtUninstall", "$RECYCLE.BIN", "GAC_MSIL",
]

_FA_HIDDEN  = 0x02
_FA_SYSTEM  = 0x04
_FA_REPARSE = 0x400

# 顏色
CLR_CANDIDATE  = "#cc2200"
CLR_ROOT       = "#1a5fa8"
CLR_PROTECTED  = "#1a5fa8"
CLR_SKIPPED    = "#aaaaaa"
CLR_ERROR      = "#993333"
CLR_EMPTY      = "#cc5500"
CLR_NORMAL     = "#222222"
CLR_AFTER_KEEP = "#444444"
CLR_DELETED    = "#aaaaaa"   # (9) 已刪除的節點（灰色刪除線效果）
CLR_BG         = "#f5f5f5"
CLR_PANEL      = "#efefef"
CLR_HEADER_L   = "#d8e8f5"
CLR_HEADER_R   = "#fde8d8"

# ── 多國語言 / locale loading ────────────────────────────────────────────────
# UI strings live in JSON files under ./locales.  This keeps FRED.py readable
# and makes translation updates possible without editing the main application.
DEFAULT_LANG_ORDER = [
    "en-US", "zh-TW", "zh-CN", "ja-JP", "ko-KR",
    "es-ES", "fr-FR", "de-DE", "pt-BR", "ru-RU",
    "th-TH", "id-ID", "ar-SA",
]
LANG_ORDER = DEFAULT_LANG_ORDER.copy()
_L: dict[str, dict[str, str]] = {}


def _resource_base() -> Path:
    """Return the base directory for source runs and PyInstaller bundles."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(getattr(sys, "_MEIPASS"))
    return Path(__file__).resolve().parent


def _resource_path(*parts: str) -> Path:
    return _resource_base().joinpath(*parts)


def _load_locales() -> None:
    """Load UI language packs from the locales directory."""
    global LANG_ORDER, _L
    locale_dir = _resource_path("locales")
    loaded: dict[str, dict[str, str]] = {}

    if locale_dir.exists():
        for path in sorted(locale_dir.glob("*.json")):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    loaded[path.stem] = {str(k): str(v) for k, v in data.items()}
            except Exception:
                # Locale loading must never prevent the app from starting.
                pass

    if not loaded:
        loaded = {
            "en-US": {
                "lang_name": "English",
                "ready": "Ready.",
                "menu_tools": "Tools",
                "menu_about": "About",
            }
        }

    ordered = [lang for lang in DEFAULT_LANG_ORDER if lang in loaded]
    ordered += sorted(lang for lang in loaded if lang not in ordered)
    LANG_ORDER = ordered
    _L = loaded


_load_locales()


def T(key: str, lang: str, **kw) -> str:
    fallback = _L.get("en-US", {})
    s = _L.get(lang, fallback).get(key, fallback.get(key, key))
    return s.format(**kw) if kw else s


# ── 資料類別 ──────────────────────────────────────────────────────────────────
@dataclass
class ScanSettings:
    ignore_file_patterns : list[str] = field(default_factory=lambda: DEFAULT_IGNORE_PATTERNS.copy())
    protected_dir_names  : list[str] = field(default_factory=lambda: DEFAULT_PROTECTED_DIRS.copy())
    protected_paths      : set[str]  = field(default_factory=set)
    unprotected_paths    : set[str]  = field(default_factory=set)
    treat_zero_as_empty  : bool = False
    ignore_hidden        : bool = False
    skip_system          : bool = True
    delete_empty_roots   : bool = False

@dataclass
class DeleteSettings:
    mode: str = "recycle"

@dataclass
class DirNode:
    path           : Path
    depth          : int
    is_root        : bool  = False
    is_scan_root   : bool  = False
    root_deletable : bool  = False
    is_empty       : bool  = False
    can_delete     : bool  = False
    is_candidate   : bool  = False
    protected      : bool  = False
    skipped        : bool  = False
    user_protected : bool  = False
    error          : Optional[str] = None
    children       : list["DirNode"] = field(default_factory=list)
    ignore_count   : int = 0
    zero_count     : int = 0
    blocking_files : int = 0
    blocking_dirs  : int = 0


# ── Windows 輔助 ───────────────────────────────────────────────────────────────
def _win_attrs(path: Path) -> Optional[int]:
    if os.name != "nt": return None
    try:
        v = ctypes.windll.kernel32.GetFileAttributesW(str(path))
        return None if v == 0xFFFFFFFF else int(v)
    except Exception: return None

def _is_hidden(p: Path) -> bool:
    if os.name == "nt":
        a = _win_attrs(p); return bool(a and (a & _FA_HIDDEN))
    return p.name.startswith(".")

def _is_system(p: Path) -> bool:
    if os.name == "nt":
        a = _win_attrs(p); return bool(a and (a & _FA_SYSTEM))
    return False

def _is_reparse(p: Path) -> bool:
    if os.name == "nt":
        a = _win_attrs(p); return bool(a and (a & _FA_REPARSE))
    return False

def _match_file(name: str, patterns: list[str]) -> bool:
    n = name.lower()
    return any(fnmatch.fnmatch(n, p.lower()) for p in patterns if p.strip())

def _match_dir_name(path: Path, names: list[str]) -> bool:
    n = path.name.lower()
    return any(n == p.strip().lower() for p in names if p.strip())

def _open_in_explorer(path: Path) -> None:
    try:
        p = path if path.is_dir() else path.parent
        if sys.platform.startswith("win"): os.startfile(str(p))  # type: ignore
        elif sys.platform == "darwin":
            import subprocess; subprocess.Popen(["open", str(p)])
        else:
            import subprocess; subprocess.Popen(["xdg-open", str(p)])
    except Exception as e:
        messagebox.showerror("Error", str(e))


# ── 掃描引擎 ──────────────────────────────────────────────────────────────────
class Scanner:
    def __init__(self, root, settings, cancel_ev, on_progress=None, on_error=None):
        self.root = root; self.s = settings; self.cancel = cancel_ev
        self.on_progress = on_progress
        self.on_error    = on_error        # (5) 錯誤回調
        self._count = 0
        self.total_scanned = 0; self.total_errors = 0
        self.candidates: list[DirNode] = []

    def run(self, as_child_root: bool = False) -> DirNode:
        # Single-root scans keep the selected folder as the displayed root.
        # Multi-root scans use a virtual root and scan each selected folder as
        # a child scan root so every selected folder remains editable/deletable.
        n = self._scan(self.root, 0 if not as_child_root else 1,
                       is_root=not as_child_root, is_scan_root=True)
        self._find_candidates(n); return n

    def _chk(self):
        if self.cancel.is_set(): raise InterruptedError("cancelled")

    def _prog(self, p):
        self._count += 1
        if self.on_progress and self._count % 50 == 0: self.on_progress(str(p))

    def _user_prot(self, path: Path) -> bool:
        return _is_user_protected_path(
            path, self.s.protected_paths, self.s.unprotected_paths
        )

    def _scan(self, path: Path, depth: int, is_root=False, is_scan_root=False) -> DirNode:
        self._chk(); self._prog(path); self.total_scanned += 1
        node = DirNode(path=path, depth=depth, is_root=is_root, is_scan_root=is_scan_root,
                       root_deletable=(is_scan_root and self.s.delete_empty_roots))
        if not is_root:
            if self._user_prot(path):
                node.user_protected = True
                node.protected = True
            if _match_dir_name(path, self.s.protected_dir_names): node.protected = True; return node
            if self.s.ignore_hidden and _is_hidden(path): node.skipped = True; return node
            if self.s.skip_system  and _is_system(path):  node.skipped = True; return node
            if _is_reparse(path): node.skipped = True; return node
        try:
            with os.scandir(path) as it:
                entries = sorted(list(it), key=lambda e: (not e.is_dir(follow_symlinks=False), e.name.lower()))
        except InterruptedError:
            # User cancellation is expected control flow, not a scan error.
            # Let it unwind to the worker so the UI records a clean "scan stopped".
            raise
        except Exception as exc:
            node.error = str(exc)
            self.total_errors += 1
            # Scan errors are always detailed in the session log. A folder
            # that cannot be scanned is never considered empty/deletable.
            if self.on_error:
                self.on_error(f"{path}: {exc}")
            return node
        for e in entries:
            self._chk(); ep = Path(e.path)
            try:
                if e.is_symlink(): node.blocking_files += 1; continue
                if e.is_dir(follow_symlinks=False):
                    child = self._scan(ep, depth+1); node.children.append(child)
                    if not (child.is_empty and child.can_delete): node.blocking_dirs += 1
                    continue
                if e.is_file(follow_symlinks=False):
                    if _match_file(e.name, self.s.ignore_file_patterns): node.ignore_count += 1; continue
                    if self.s.treat_zero_as_empty:
                        try:
                            if e.stat(follow_symlinks=False).st_size == 0: node.zero_count += 1; continue
                        except Exception: pass
                    node.blocking_files += 1; continue
                node.blocking_files += 1
            except InterruptedError:
                # User cancellation is expected control flow, not a filesystem error.
                # Do not count it as a scan error and do not emit per-parent warnings.
                raise
            except Exception as exc:
                self.total_errors += 1; node.blocking_files += 1
                err_msg = f"entry error: {ep}: {exc}"
                if not node.error: node.error = err_msg
                # Scan errors are always detailed in the session log.
                if self.on_error:
                    self.on_error(err_msg)
        node.is_empty = (node.blocking_files == 0 and node.blocking_dirs == 0
                         and not node.protected and not node.skipped and not node.error)
        node.can_delete = node.is_empty and (not is_root or self.s.delete_empty_roots) and (not node.is_scan_root or self.s.delete_empty_roots)
        return node

    def _find_candidates(self, node: DirNode):
        if node.can_delete:
            node.is_candidate = True; self.candidates.append(node)
            return
        for c in node.children:
            self._find_candidates(c)


# ── 在現有樹上重算保護狀態與候選節點（不重新掃描磁碟）────────────────────────
def _path_contains(norm_path: str, rule_path: str) -> bool:
    """Return True when norm_path is rule_path or is below rule_path."""
    return norm_path == rule_path or norm_path.startswith(rule_path + os.sep)


def _norm_path(path: Path | str) -> str:
    return str(Path(path).resolve())


def _nearest_user_protection_state(
    path: Path,
    protected_paths: set[str],
    unprotected_paths: set[str] | None = None,
) -> Optional[bool]:
    """Return the nearest explicit user protection rule for a path.

    True means protected, False means explicitly unprotected, and None means
    no user rule applies.  More specific child rules override ancestor rules.
    """
    unprotected_paths = unprotected_paths or set()
    try:
        norm = _norm_path(path)
    except Exception:
        return None

    best_len = -1
    best_state: Optional[bool] = None

    for pp in protected_paths:
        try:
            rule = _norm_path(pp)
            if _path_contains(norm, rule) and len(rule) > best_len:
                best_len = len(rule)
                best_state = True
        except Exception:
            pass

    for pp in unprotected_paths:
        try:
            rule = _norm_path(pp)
            # >= lets an exact explicit unprotect override a stale exact protect
            if _path_contains(norm, rule) and len(rule) >= best_len:
                best_len = len(rule)
                best_state = False
        except Exception:
            pass

    return best_state


def _is_user_protected_path(
    path: Path,
    protected_paths: set[str],
    unprotected_paths: set[str] | None = None,
) -> bool:
    return _nearest_user_protection_state(path, protected_paths, unprotected_paths) is True


def recompute_protection(
    node: DirNode,
    protected_paths: set[str],
    unprotected_paths: set[str] | None = None,
) -> None:
    """Recompute manual protection and top-level delete candidates in memory."""
    _recompute_node(node, protected_paths, unprotected_paths or set(), is_root=node.is_root)
    _reset_candidates(node)
    _find_candidates_inplace(node)


def _recompute_node(
    node: DirNode,
    protected_paths: set[str],
    unprotected_paths: set[str],
    is_root: bool,
) -> None:
    """Top-down manual protection recompute, then bottom-up emptiness recompute."""
    if not is_root:
        was_user = node.user_protected
        state = _nearest_user_protection_state(node.path, protected_paths, unprotected_paths)
        node.user_protected = (state is True)
        if not hasattr(node, '_base_protected'):
            node._base_protected = node.protected and not was_user  # type: ignore[attr-defined]
        node.protected = node.user_protected or node._base_protected  # type: ignore[attr-defined]

    for child in node.children:
        _recompute_node(child, protected_paths, unprotected_paths, is_root=False)

    if not is_root:
        _recompute_emptiness(node)


def _recompute_emptiness(node: DirNode) -> None:
    """重算此節點的 is_empty / can_delete（子節點已算好）。
    
    重要：不能使用掃描時記錄的靜態 blocking_dirs，
    必須動態計算子節點中「無法刪除」的數量。
    """
    if node.protected or node.skipped or node.error:
        node.is_empty   = False
        node.can_delete = False
        return
    # 動態重算 blocking_dirs：子節點中非空（或不可刪）的數量
    bd = sum(1 for c in node.children
             if not (c.is_empty and c.can_delete
                     and not c.protected and not c.skipped))
    node.is_empty   = (node.blocking_files == 0 and bd == 0)
    # Scan roots are only candidates when they were allowed by the scan settings.
    node.can_delete = node.is_empty and (not node.is_scan_root or node.root_deletable)


def _reset_candidates(node: DirNode) -> None:
    """清除所有 is_candidate 旗標。"""
    node.is_candidate = False
    for c in node.children:
        _reset_candidates(c)


def _find_candidates_inplace(node: DirNode) -> None:
    """重新找出最高層候選節點（與 Scanner._find_candidates 邏輯相同）。"""
    if node.can_delete:
        node.is_candidate = True
        return
    for c in node.children:
        _find_candidates_inplace(c)


def collect_candidates(node: DirNode) -> list[DirNode]:
    """收集所有 is_candidate=True 的節點。"""
    result: list[DirNode] = []
    _collect(node, result)
    return result


def _collect(node: DirNode, result: list) -> None:
    if node.is_candidate:
        result.append(node)
    else:
        for c in node.children:
            _collect(c, result)


# ── 刪除後結構 ────────────────────────────────────────────────────────────────
def build_after_tree(root_node: DirNode) -> Optional[DirNode]:
    return _clone_keep(root_node)

def _clone_keep(node: DirNode) -> Optional[DirNode]:
    if node.is_candidate: return None
    clone = DirNode(path=node.path, depth=node.depth, is_root=node.is_root,
                    is_scan_root=node.is_scan_root, root_deletable=node.root_deletable,
                    is_empty=node.is_empty, can_delete=node.can_delete,
                    protected=node.protected, skipped=node.skipped,
                    user_protected=node.user_protected, error=node.error,
                    ignore_count=node.ignore_count, zero_count=node.zero_count,
                    blocking_files=node.blocking_files, blocking_dirs=node.blocking_dirs)
    for child in node.children:
        c = _clone_keep(child)
        if c is not None: clone.children.append(c)
    return clone


# ── 設定存取 ──────────────────────────────────────────────────────────────────
def load_settings() -> dict:
    try:
        if CONFIG_FILE.exists(): return json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    except Exception: pass
    return {}

def save_settings(data: dict) -> None:
    try:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        CONFIG_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception: pass

# ── 樹狀面板元件 ──────────────────────────────────────────────────────────────
class TreePanel(tk.Frame):
    def __init__(self, parent, title: str, header_color: str, **kw):
        super().__init__(parent, bg=CLR_BG, **kw)
        hdr = tk.Frame(self, bg=header_color, pady=5, padx=10)
        hdr.pack(fill=tk.X)
        self.title_lbl = tk.Label(hdr, text=title, bg=header_color,
                                  font=("", 10, "bold"), anchor="w")
        self.title_lbl.pack(side=tk.LEFT)
        self.count_lbl = tk.Label(hdr, text="", bg=header_color, font=("", 9), fg="#444")
        self.count_lbl.pack(side=tk.RIGHT)
        tf = tk.Frame(self, bg=CLR_BG)
        tf.pack(fill=tk.BOTH, expand=True)
        self.tree = ttk.Treeview(tf, show="tree", selectmode="extended")
        vsb = ttk.Scrollbar(tf, orient=tk.VERTICAL, command=self.tree.yview)
        hsb = ttk.Scrollbar(self, orient=tk.HORIZONTAL, command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        hsb.pack(fill=tk.X)
        self._apply_styles()

    def _apply_styles(self):
        t = self.tree
        t.tag_configure("candidate",    foreground=CLR_CANDIDATE, font=("", 9, "bold"))
        t.tag_configure("empty",        foreground=CLR_EMPTY,     font=("", 9))
        t.tag_configure("root",         foreground=CLR_ROOT,      font=("", 9, "bold"))
        t.tag_configure("protected",    foreground=CLR_PROTECTED, font=("", 9, "italic"))
        t.tag_configure("user_protect", foreground=CLR_PROTECTED, font=("", 9, "italic bold"))
        t.tag_configure("skipped",      foreground=CLR_SKIPPED,   font=("", 9, "italic"))
        t.tag_configure("error",        foreground=CLR_ERROR,     font=("", 9, "italic"))
        t.tag_configure("normal",       foreground=CLR_NORMAL,    font=("", 9))
        t.tag_configure("after_keep",   foreground=CLR_AFTER_KEEP,font=("", 9))
        t.tag_configure("deleted",      foreground=CLR_DELETED,   font=("", 9, "italic"))  # (9)

    def clear(self):
        self.tree.delete(*self.tree.get_children())
        self.count_lbl.config(text="")

    def set_count(self, text: str):
        self.count_lbl.config(text=text)


# ── 主 GUI ────────────────────────────────────────────────────────────────────
class FREDApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self._lang = "en-US"

        # 狀態
        self._cancel_ev   = threading.Event()
        self._ui_queue: queue.Queue = queue.Queue()
        self._scan_result : Optional[DirNode] = None
        self._candidates  : list[DirNode]     = []
        self._scan_path   : Optional[Path]    = None
        self._scan_paths  : list[Path] = []
        self._scan_thread : Optional[threading.Thread] = None
        self._node_map_left: dict[str, DirNode] = {}
        self._node_map_right: dict[str, DirNode] = {}
        self._iid_map_left: dict[int, str] = {}   # (9) node id → tree iid
        self._iid_map_right: dict[int, str] = {}
        self._user_protected_paths: set[str] = set()
        self._user_unprotected_paths: set[str] = set()
        self._pending_after_scan_action: Optional[str] = None
        self._last_scan_total: int = 0
        self._last_scan_errors: int = 0
        self._current_log_path: Optional[Path] = None
        self._log_records: list[dict] = []
        self._settings_rescan_job: Optional[str] = None
        self._ignore_rules_signature: tuple[str, ...] = tuple()
        self._protect_rules_signature: tuple[str, ...] = tuple()

        # 設定變數
        self._zero_var     = tk.BooleanVar(value=False)
        self._hidden_var   = tk.BooleanVar(value=False)
        self._system_var   = tk.BooleanVar(value=True)
        self._mode_var     = tk.StringVar(value="recycle")
        self._show_full_tree_var = tk.BooleanVar(value=False)
        self._refresh_before_preview_var = tk.BooleanVar(value=True)
        self._delete_empty_roots_var = tk.BooleanVar(value=False)
        self._trees_collapsed_manually = False
        self._delete_in_progress = False
        self._delete_started_at: Optional[float] = None

        self._build_ui()
        self._load_settings()
        self._init_session_log()
        self._poll()

        # (4) 任何設定變更時自動儲存
        for var in [self._zero_var, self._hidden_var, self._system_var,
                    self._mode_var, self._show_full_tree_var,
                    self._refresh_before_preview_var, self._delete_empty_roots_var]:
            var.trace_add("write", lambda *_: self._autosave())

        if DND_AVAILABLE:
            self.root.drop_target_register(DND_FILES)   # type: ignore
            self.root.dnd_bind("<<Drop>>", self._on_drop)  # type: ignore

        # (4) 關閉視窗時儲存 geometry
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        # (4) 啟動時背景檢查更新
        threading.Thread(target=self._check_update_bg, daemon=True).start()

    # ── 翻譯捷徑 ──────────────────────────────────────────────────────────────
    def _(self, key: str, **kw) -> str:
        return T(key, self._lang, **kw)

    # ── UI 建構 ───────────────────────────────────────────────────────────────
    def _screen_work_area(self) -> tuple[int, int, int, int]:
        """Return the usable desktop area as (x, y, width, height).

        On Windows this uses the system work area, which excludes the taskbar.
        Falling back to Tk's screen size keeps the app portable for non-Windows
        source runs and for unusual environments where the Win32 call fails.
        """
        try:
            screen_w = self.root.winfo_screenwidth()
            screen_h = self.root.winfo_screenheight()
        except Exception:
            screen_w, screen_h = 1400, 780

        if os.name == "nt":
            try:
                class RECT(ctypes.Structure):
                    _fields_ = [
                        ("left", ctypes.c_long),
                        ("top", ctypes.c_long),
                        ("right", ctypes.c_long),
                        ("bottom", ctypes.c_long),
                    ]

                rect = RECT()
                SPI_GETWORKAREA = 0x0030
                ok = ctypes.windll.user32.SystemParametersInfoW(
                    SPI_GETWORKAREA, 0, ctypes.byref(rect), 0
                )
                if ok:
                    work_w = max(1, int(rect.right - rect.left))
                    work_h = max(1, int(rect.bottom - rect.top))
                    return int(rect.left), int(rect.top), work_w, work_h
            except Exception:
                pass

        return 0, 0, int(screen_w), int(screen_h)

    def _default_window_metrics(self) -> tuple[int, int, int, int, int, int, int, int]:
        """Return default and bounded window sizes for the current work area.

        This helper is used both on startup and when the user clicks
        "Reset to defaults".  It deliberately uses the desktop work area
        instead of the raw monitor size so the reset window does not extend
        under the Windows taskbar.
        """
        work_x, work_y, work_w, work_h = self._screen_work_area()

        # Leave a small safety margin for the title bar, borders, and taskbar
        # interaction. Tk geometry is client-area based, so using the exact
        # work-area height can still make the outer window overlap the taskbar.
        margin_x = 40
        margin_y = 80
        usable_w = max(640, work_w - margin_x)
        usable_h = max(560, work_h - margin_y)

        default_w = min(usable_w, min(1500, max(1000, work_w - 80)))
        # v1.2026.07.01: keep the 1.20x height preference, but cap it to the
        # usable work area so Reset cannot push the bottom under the taskbar.
        base_h = min(920, max(700, usable_h))
        default_h = min(usable_h, int(base_h * 1.20))
        min_w = min(1100, default_w)
        min_h = min(720, default_h)
        return default_w, default_h, min_w, min_h, work_w, work_h, work_x, work_y

    def _apply_default_window_geometry(self) -> None:
        """Apply the default size and force the top-left into the work area.

        Tk geometry strings are not always applied immediately on Windows,
        especially after a user has moved/resized the window or if the window
        was previously zoomed.  Reset therefore explicitly returns the window
        to the normal state, moves the top-left corner first, then applies the
        bounded size with the same coordinates.
        """
        default_w, default_h, min_w, min_h, work_w, work_h, work_x, work_y = self._default_window_metrics()
        try:
            self.root.state("normal")
        except Exception:
            pass
        try:
            # Keep the OS from accepting a client area larger than the usable
            # work area while geometry is being recalculated.
            self.root.maxsize(work_w, work_h)
        except Exception:
            pass
        self.root.minsize(min_w, min_h)

        # Move first, then resize.  This avoids the reset case where the size
        # is restored but the old middle-of-screen position is kept, pushing the
        # bottom/right edges off screen.
        self.root.geometry(f"+{work_x}+{work_y}")
        self.root.update_idletasks()
        self.root.geometry(f"{default_w}x{default_h}+{work_x}+{work_y}")
        self.root.update_idletasks()

    def _schedule_default_window_geometry(self) -> None:
        """Re-apply default geometry after Tk finishes pending layout work."""
        for delay in (20, 80, 200):
            self.root.after(delay, self._apply_default_window_geometry)

    def _build_ui(self):
        self.root.configure(bg=CLR_BG)
        # Keep the default window comfortably large, but never larger than the screen.
        self._apply_default_window_geometry()

        # ── 選單列 ──────────────────────────────────────────────────────────
        self._menubar = tk.Menu(self.root, tearoff=0)
        self.root.config(menu=self._menubar)

        # Tools 選單
        self._menu_tools = tk.Menu(self._menubar, tearoff=0)
        self._menubar.add_cascade(label="Tools", menu=self._menu_tools)
        self._menu_tools.add_command(label="Open log folder",
                                     command=self._open_log_dir)
        self._menu_tools.add_command(label="Open settings folder",
                                     command=self._open_cfg_dir)

        # About 選單
        self._menu_about = tk.Menu(self._menubar, tearoff=0)
        self._menubar.add_cascade(label="About", menu=self._menu_about)
        self._menu_about.add_command(label="About FRED",
                                     command=self._show_about)
        self._menu_about.add_separator()
        self._menu_about.add_command(label="GitHub Repository",
                                     command=lambda: webbrowser.open(APP_GITHUB))
        self._menu_about.add_command(label="Releases",
                                     command=lambda: webbrowser.open(APP_RELEASES))
        self._menu_about.add_command(label="Sponsor / Buy Me a Coffee",
                                     command=lambda: webbrowser.open(APP_BMC))
        self._menu_about.add_separator()
        self._menu_about.add_command(label="Report a Bug (attach log)",
                                     command=self._report_bug)
        self._menu_about.add_command(label="Contact the Author",
                                     command=self._contact_author)

        # 頂部路徑列
        top = tk.Frame(self.root, bg=CLR_BG, pady=8, padx=10)
        top.pack(fill=tk.X)
        self._scan_dir_lbl = tk.Label(top, text="", bg=CLR_BG, font=("", 10))
        self._scan_dir_lbl.pack(side=tk.LEFT)
        self._path_var = tk.StringVar()
        path_entry = tk.Entry(top, textvariable=self._path_var, width=70, font=("", 10))
        path_entry.pack(side=tk.LEFT, padx=(4, 4))
        path_entry.bind("<Return>", lambda _: self._start_scan())
        self._browse_btn = tk.Button(top, text="", command=self._browse,
                                     relief=tk.FLAT, bg="#d8d8d8", padx=8)
        self._browse_btn.pack(side=tk.LEFT)
        self._dnd_lbl = tk.Label(top, text="", bg=CLR_BG, font=("", 9), fg="#777")
        self._dnd_lbl.pack(side=tk.LEFT, padx=4)

        # 語言選擇（右側）
        lang_fr = tk.Frame(top, bg=CLR_BG)
        lang_fr.pack(side=tk.RIGHT, padx=4)
        self._lang_lbl = tk.Label(lang_fr, text="", bg=CLR_BG, font=("", 9))
        self._lang_lbl.pack(side=tk.LEFT)
        lang_names = [_L[c].get("lang_name", c) for c in LANG_ORDER]
        self._lang_combo = ttk.Combobox(lang_fr, values=lang_names, width=20,
                                        state="readonly", font=("", 9))
        self._lang_combo.pack(side=tk.LEFT, padx=(4, 0))
        self._lang_combo.bind("<<ComboboxSelected>>", self._on_lang_change)

        # 主體
        self._main_paned = tk.PanedWindow(self.root, orient=tk.HORIZONTAL,
                                          sashwidth=5, bg="#bbbbbb")
        self._main_paned.pack(fill=tk.BOTH, expand=True, padx=6, pady=(0, 4))
        self._build_trees_area(self._main_paned)
        self._build_settings_panel(self._main_paned)
        self._main_paned.bind("<ButtonRelease-1>", lambda _e: self._save_layout_settings())
        self._last_root_size = (0, 0)
        self.root.bind("<Configure>", self._on_root_configure)

        # 底部狀態 + 按鈕（按鈕固定在右側，避免長狀態文字把按鈕擠出畫面）
        bottom = tk.Frame(self.root, bg=CLR_PANEL, pady=6, padx=10)
        # Allocate the bottom action bar before the expandable main pane so it
        # remains visible even when the user makes the window small.
        bottom.pack(fill=tk.X, side=tk.BOTTOM, before=self._main_paned)
        self._status_var = tk.StringVar(value="")

        btn_row = tk.Frame(bottom, bg=CLR_PANEL)
        btn_row.pack(side=tk.RIGHT)

        # (1) 按鈕：可用時白色文字 + 正常背景；不可用時黑色文字 + 淡化背景
        self._scan_btn    = tk.Button(btn_row, text="", command=self._start_scan,
                                      relief=tk.FLAT, padx=14, pady=4, font=("", 10, "bold"))
        self._cancel_btn  = tk.Button(btn_row, text="", command=self._cancel,
                                      relief=tk.FLAT, padx=10, pady=4, font=("", 10))
        self._preview_btn = tk.Button(btn_row, text="", command=self._preview_delete,
                                      relief=tk.FLAT, padx=12, pady=4, font=("", 10, "bold"))
        self._delete_btn  = tk.Button(btn_row, text="", command=self._confirm_delete_all,
                                      relief=tk.FLAT, padx=12, pady=4, font=("", 10, "bold"))

        self._btn_colors = {
            self._scan_btn:    ("#1a5fa8", "#b0c8e0"),
            self._cancel_btn:  ("#cc4444", "#e8b8b8"),
            self._preview_btn: ("#e07800", "#f0cc99"),
            self._delete_btn:  ("#cc2200", "#f0a090"),
        }
        self._apply_btn_state(self._scan_btn,    enabled=True)
        self._apply_btn_state(self._cancel_btn,  enabled=False)
        self._apply_btn_state(self._preview_btn, enabled=False)
        self._apply_btn_state(self._delete_btn,  enabled=False)

        for w in [self._delete_btn, self._preview_btn, self._cancel_btn, self._scan_btn]:
            w.pack(side=tk.RIGHT, padx=4)

        self._status_label = tk.Label(bottom, textvariable=self._status_var, bg=CLR_PANEL,
                                      anchor="w", font=("", 10), width=1)
        self._status_label.pack(side=tk.LEFT, fill=tk.X, expand=True)

    def _build_trees_area(self, parent_paned):
        trees_outer = tk.Frame(parent_paned, bg=CLR_BG)
        parent_paned.add(trees_outer, minsize=400, width=950)

        opt_bar = tk.Frame(trees_outer, bg="#e8e8e8", pady=4, padx=10)
        opt_bar.pack(fill=tk.X)
        self._show_full_tree_chk = tk.Checkbutton(
            opt_bar, text="",
            variable=self._show_full_tree_var,
            bg="#e8e8e8",
            command=self._on_toggle_full_tree,
        )
        self._show_full_tree_chk.pack(side=tk.LEFT)
        self._expand_all_btn = tk.Button(
            opt_bar, text="", command=self._expand_all_trees,
            bg="#d8d8d8", relief=tk.FLAT, padx=8
        )
        self._expand_all_btn.pack(side=tk.RIGHT, padx=(4, 0))
        self._collapse_all_btn = tk.Button(
            opt_bar, text="", command=self._collapse_all_trees,
            bg="#d8d8d8", relief=tk.FLAT, padx=8
        )
        self._collapse_all_btn.pack(side=tk.RIGHT, padx=(4, 0))

        # (8) 垂直 PanedWindow：上半部樹狀 / 下半部 Log（可拖動分隔線）
        self._v_paned = tk.PanedWindow(trees_outer, orient=tk.VERTICAL,
                                       sashwidth=5, bg="#bbbbbb")
        self._v_paned.pack(fill=tk.BOTH, expand=True)

        # 上半：兩棵樹
        trees_frame = tk.Frame(self._v_paned, bg=CLR_BG)
        self._v_paned.add(trees_frame, minsize=200)

        self._tree_paned = tk.PanedWindow(trees_frame, orient=tk.HORIZONTAL,
                                          sashwidth=4, bg="#bbbbbb")
        self._tree_paned.pack(fill=tk.BOTH, expand=True)
        self._panel_left  = TreePanel(self._tree_paned, "", CLR_HEADER_L)
        self._panel_right = TreePanel(self._tree_paned, "", CLR_HEADER_R)
        self._tree_paned.add(self._panel_left,  minsize=200)
        self._tree_paned.add(self._panel_right, minsize=200)

        # 下半：Log（可拖動調整高度，預設較小）
        log_frame = tk.Frame(self._v_paned, bg=CLR_BG)
        self._v_paned.add(log_frame, minsize=60)
        self._log_frame = tk.LabelFrame(log_frame, text="Log", padx=4, pady=4)
        self._log_frame.pack(fill=tk.BOTH, expand=True)
        self._log = scrolledtext.ScrolledText(self._log_frame, wrap=tk.WORD,
                                              font=("Consolas", 8), state=tk.DISABLED)
        self._log.pack(fill=tk.BOTH, expand=True)
        self._log_ctx = tk.Menu(self.root, tearoff=0)
        self._log_ctx.add_command(label="Copy", command=self._copy_log_selection)
        self._log_ctx.add_command(label="Select all", command=self._select_all_log)
        self._log.bind("<Button-3>", self._show_log_context_menu)
        # (5) 啟動後把 sash 設到偏下位置，讓 log 預設高度較小（約 120px）
        self._v_paned.bind("<ButtonRelease-1>", lambda _e: self._save_layout_settings())
        self._tree_paned.bind("<ButtonRelease-1>", lambda _e: self._save_layout_settings())
        self._v_paned.after(180, self._restore_layout_settings)
        self._v_paned.after(500, self._restore_layout_settings)

        # 右鍵選單
        self._ctx = tk.Menu(self.root, tearoff=0)
        self._ctx.add_command(label="", command=self._protect_selected)
        self._ctx.add_command(label="", command=self._unprotect_selected)
        self._ctx.add_separator()
        self._ctx.add_command(label="", command=self._open_selected)
        self._ctx.add_command(label="", command=self._copy_path)
        self._panel_left.tree.bind("<Button-3>", self._on_left_right_click)
        self._panel_left.tree.bind("<Double-1>", self._on_left_double)

    def _make_auto_scroll_text(self, parent, height: int = 6) -> tk.Text:
        """Create a Text widget with a vertical scrollbar and an auto-hiding horizontal scrollbar."""
        box = tk.Frame(parent, bg=CLR_PANEL)
        box.pack(fill=tk.BOTH, expand=True)
        box.grid_rowconfigure(0, weight=1)
        box.grid_columnconfigure(0, weight=1)

        txt = tk.Text(box, height=height, wrap=tk.NONE, font=("Consolas", 9), undo=False)
        vsb = ttk.Scrollbar(box, orient=tk.VERTICAL, command=txt.yview)
        hsb = ttk.Scrollbar(box, orient=tk.HORIZONTAL, command=txt.xview)
        txt.configure(yscrollcommand=vsb.set)

        def xscroll(first, last):
            try:
                f = float(first); l = float(last)
                hsb.set(first, last)
                if f <= 0.0 and l >= 1.0:
                    hsb.grid_remove()
                else:
                    hsb.grid(row=1, column=0, sticky="ew")
            except Exception:
                pass

        txt.configure(xscrollcommand=xscroll)
        txt.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        hsb.grid_remove()
        txt._fred_hsb = hsb  # type: ignore[attr-defined]
        txt.bind("<Configure>", lambda _e: self._update_text_hscroll(txt), add="+")
        return txt

    def _update_text_hscroll(self, txt: tk.Text) -> None:
        """Refresh an auto-hiding horizontal scrollbar for a Text widget."""
        try:
            hsb = txt._fred_hsb  # type: ignore[attr-defined]
            first, last = txt.xview()
            hsb.set(first, last)
            if first <= 0.0 and last >= 1.0:
                hsb.grid_remove()
            else:
                hsb.grid(row=1, column=0, sticky="ew")
        except Exception:
            pass

    def _refresh_config_text_scrollbars(self) -> None:
        """Refresh auto-hiding horizontal scrollbars in the settings text boxes."""
        for attr in ("_ignore_txt", "_protect_txt"):
            try:
                self._update_text_hscroll(getattr(self, attr))
            except Exception:
                pass

    def _build_settings_panel(self, parent_paned):
        """Build the right settings pane with automatic vertical scrolling.

        The Save/Reset buttons are kept outside the scrollable region so they
        remain reachable even when the main window is resized smaller than the
        settings content.
        """
        outer = tk.Frame(parent_paned, bg=CLR_PANEL, padx=0, pady=0)
        parent_paned.add(outer, minsize=260, width=420)
        outer.grid_rowconfigure(0, weight=1)
        outer.grid_rowconfigure(1, weight=0)
        outer.grid_columnconfigure(0, weight=1)

        scroll_area = tk.Frame(outer, bg=CLR_PANEL)
        scroll_area.grid(row=0, column=0, sticky="nsew")
        scroll_area.grid_rowconfigure(0, weight=1)
        scroll_area.grid_columnconfigure(0, weight=1)

        self._settings_canvas = tk.Canvas(scroll_area, bg=CLR_PANEL, highlightthickness=0)
        # Use a classic Tk scrollbar here so we can control width reliably on Windows.
        # Default Windows/Tk scrollbars are roughly 16 px; 32 px is intentionally
        # about twice as thick for easier grabbing on the far-right settings pane.
        self._settings_vsb = tk.Scrollbar(scroll_area, orient=tk.VERTICAL,
                                          command=self._settings_canvas.yview, width=24)
        self._settings_canvas.configure(yscrollcommand=self._settings_vsb.set)
        self._settings_canvas.grid(row=0, column=0, sticky="nsew")

        self._settings_scroll_frame = tk.Frame(self._settings_canvas, bg=CLR_PANEL, padx=10, pady=8)
        self._settings_window_id = self._settings_canvas.create_window(
            (0, 0), window=self._settings_scroll_frame, anchor="nw"
        )

        def _update_settings_scrollbar(_event=None):
            try:
                self._settings_canvas.configure(scrollregion=self._settings_canvas.bbox("all"))
                canvas_h = self._settings_canvas.winfo_height()
                content_h = self._settings_scroll_frame.winfo_reqheight()
                canvas_w = self._settings_canvas.winfo_width()
                if canvas_w > 1:
                    self._settings_canvas.itemconfigure(self._settings_window_id, width=canvas_w)
                if content_h > canvas_h + 2:
                    self._settings_vsb.grid(row=0, column=1, sticky="ns")
                else:
                    self._settings_vsb.grid_remove()
                    self._settings_canvas.yview_moveto(0)
            except Exception:
                pass

        def _on_settings_mousewheel(event):
            try:
                if self._settings_vsb.winfo_ismapped():
                    self._settings_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
                    return "break"
            except Exception:
                pass
            return None

        self._settings_scroll_frame.bind("<Configure>", _update_settings_scrollbar)
        self._settings_canvas.bind("<Configure>", _update_settings_scrollbar)
        self._settings_canvas.bind("<MouseWheel>", _on_settings_mousewheel)
        self._settings_scroll_frame.bind("<MouseWheel>", _on_settings_mousewheel)

        frame = self._settings_scroll_frame

        self._settings_title_lbl = tk.Label(frame, text="", bg=CLR_PANEL,
                                             font=("", 11, "bold"))
        self._settings_title_lbl.pack(anchor="w", pady=(0, 6))

        # 刪除模式
        self._del_mode_frame = ttk.LabelFrame(frame, text="", padding=6)
        self._del_mode_frame.pack(fill=tk.X, pady=(0, 8))
        self._rb_recycle = tk.Radiobutton(self._del_mode_frame, text="",
                                          variable=self._mode_var, value="recycle",
                                          bg=CLR_PANEL, anchor="w")
        self._rb_perm    = tk.Radiobutton(self._del_mode_frame, text="",
                                          variable=self._mode_var, value="permanent",
                                          bg=CLR_PANEL, anchor="w")
        self._rb_recycle.pack(fill=tk.X, pady=1)
        self._rb_perm.pack(fill=tk.X, pady=1)
        self._no_s2t_lbl = tk.Label(self._del_mode_frame, text="",
                                    bg=CLR_PANEL, fg="#cc5500", font=("", 8),
                                    wraplength=280, justify="left")
        if not SEND2TRASH_AVAILABLE:
            self._no_s2t_lbl.pack(anchor="w", pady=(2, 0))
            self._mode_var.set("permanent")

        # 掃描選項
        self._scan_opts_frame = ttk.LabelFrame(frame, text="", padding=6)
        self._scan_opts_frame.pack(fill=tk.X, pady=(0, 8))
        self._chk_zero   = tk.Checkbutton(
            self._scan_opts_frame, text="", variable=self._zero_var,
            bg=CLR_PANEL, anchor="w", command=self._on_scan_affecting_option_change,
        )
        self._chk_hidden = tk.Checkbutton(
            self._scan_opts_frame, text="", variable=self._hidden_var,
            bg=CLR_PANEL, anchor="w", command=self._on_scan_affecting_option_change,
        )
        self._chk_system = tk.Checkbutton(
            self._scan_opts_frame, text="", variable=self._system_var,
            bg=CLR_PANEL, anchor="w", command=self._on_scan_affecting_option_change,
        )
        self._chk_refresh_preview = tk.Checkbutton(
            self._scan_opts_frame, text="",
            variable=self._refresh_before_preview_var, bg=CLR_PANEL, anchor="w"
        )
        self._chk_delete_empty_roots = tk.Checkbutton(
            self._scan_opts_frame, text="",
            variable=self._delete_empty_roots_var, bg=CLR_PANEL, anchor="w",
            command=self._on_scan_affecting_option_change
        )
        for w in [self._chk_zero, self._chk_hidden, self._chk_system,
                  self._chk_refresh_preview, self._chk_delete_empty_roots]:
            w.pack(fill=tk.X, pady=1)
        # 手動保護路徑
        self._man_prot_frame = ttk.LabelFrame(frame, text="", padding=6)
        self._man_prot_frame.pack(fill=tk.X, pady=(0, 8))
        prot_list_frame = tk.Frame(self._man_prot_frame, bg=CLR_PANEL)
        prot_list_frame.pack(fill=tk.BOTH, expand=True)
        self._prot_scrollbar = ttk.Scrollbar(prot_list_frame, orient=tk.VERTICAL)
        self._prot_listbox = tk.Listbox(
            prot_list_frame, height=4, font=("Consolas", 8),
            selectmode=tk.EXTENDED, yscrollcommand=self._prot_scrollbar.set,
            exportselection=False,
        )
        self._prot_scrollbar.config(command=self._prot_listbox.yview)
        self._prot_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self._prot_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        pbtn = tk.Frame(self._man_prot_frame, bg=CLR_PANEL)
        pbtn.pack(fill=tk.X, pady=(4, 0))
        self._rem_sel_btn = tk.Button(pbtn, text="",
                                      command=self._remove_protection_from_list,
                                      bg="#888", fg="white", relief=tk.FLAT, padx=6)
        self._clr_all_btn = tk.Button(pbtn, text="",
                                      command=self._clear_all_protections,
                                      bg="#aaa", fg="white", relief=tk.FLAT, padx=6)
        self._rem_sel_btn.pack(side=tk.LEFT)
        self._clr_all_btn.pack(side=tk.LEFT, padx=4)

        # 忽略檔案
        self._ignore_frame = ttk.LabelFrame(frame, text="", padding=6)
        self._ignore_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 8))
        self._ignore_txt = self._make_auto_scroll_text(self._ignore_frame, height=6)
        self._ignore_txt.bind(
            "<KeyRelease>",
            lambda e: self._on_config_text_keyrelease(e, self._ignore_txt, "ignore"),
        )
        self._ignore_txt.bind("<Return>", self._on_config_text_return)

        # 跳過資料夾
        self._skip_frame = ttk.LabelFrame(frame, text="", padding=6)
        self._skip_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 8))
        self._protect_txt = self._make_auto_scroll_text(self._skip_frame, height=6)
        self._protect_txt.bind(
            "<KeyRelease>",
            lambda e: self._on_config_text_keyrelease(e, self._protect_txt, "protect"),
        )
        self._protect_txt.bind("<Return>", self._on_config_text_return)

        # 固定在設定欄底部的儲存/重設按鈕；視窗變小時仍可直接按到。
        br = tk.Frame(outer, bg=CLR_PANEL, padx=10, pady=4)
        br.grid(row=1, column=0, sticky="ew", pady=(4, 8))
        self._save_btn  = tk.Button(br, text="", command=lambda: self._save_settings(silent=False, rescan=True),
                                    bg="#1a5fa8", fg="white", relief=tk.FLAT, padx=8)
        self._reset_btn = tk.Button(br, text="", command=self._reset_settings,
                                    bg="#888",    fg="white", relief=tk.FLAT, padx=8)
        self._save_btn.pack(side=tk.LEFT)
        self._reset_btn.pack(side=tk.LEFT, padx=6)

    # ── 語言套用 ──────────────────────────────────────────────────────────────
    def _apply_lang(self):
        self.root.title(f"{APP_NAME}  ({APP_SHORT})  v{APP_VERSION}")
        self._scan_dir_lbl.config(text=self._("scan_dir"))
        self._browse_btn.config(text=self._("browse"))
        if DND_AVAILABLE: self._dnd_lbl.config(text=self._("dnd_hint"))
        self._lang_lbl.config(text=self._("language") + "：")
        idx = LANG_ORDER.index(self._lang) if self._lang in LANG_ORDER else 0
        self._lang_combo.current(idx)
        # Avoid leaving the selected language highlighted after applying/changing languages.
        try:
            self._lang_combo.selection_clear()
        except Exception:
            pass
        self.root.after(1, self.root.focus_set)

        self._show_full_tree_chk.config(text=self._("show_full_tree"))
        self._expand_all_btn.config(text=self._("expand_all"))
        self._collapse_all_btn.config(text=self._("collapse_all"))
        self._panel_left.title_lbl.config(text=self._("left_title"))
        self._panel_right.title_lbl.config(text=self._("right_title"))
        self._log_frame.config(text=self._("log_title"))

        self._scan_btn.config(text=self._("scan_btn"))
        self._cancel_btn.config(text=self._("cancel_btn"))
        self._preview_btn.config(text=self._("preview_btn"))
        self._delete_btn.config(text=self._("delete_btn"))

        # (2) 若已有掃描結果則恢復掃描完成訊息（不顯示 ready）
        if self._scan_result and self._last_scan_total > 0:
            msg = self._("scan_done", total=self._last_scan_total, cands=len(self._candidates))
            if self._last_scan_errors:
                msg += self._("scan_done_err", errors=self._last_scan_errors)
            self._status(msg)
        else:
            self._status(self._("ready"))

        self._settings_title_lbl.config(text=self._("settings_title"))
        self._del_mode_frame.config(text=self._("delete_mode"))
        self._rb_recycle.config(text=self._("recycle"))
        self._rb_perm.config(text=self._("permanent"))
        self._no_s2t_lbl.config(text=self._("no_send2trash"))
        self._scan_opts_frame.config(text=self._("scan_opts"))
        self._chk_zero.config(text=self._("opt_zero"))
        self._chk_hidden.config(text=self._("opt_hidden"))
        self._chk_system.config(text=self._("opt_system"))
        self._chk_refresh_preview.config(text=self._("opt_refresh_before_preview"))
        self._chk_delete_empty_roots.config(text=self._("opt_delete_empty_roots"))
        self._man_prot_frame.config(text=self._("manual_prot"))
        self._rem_sel_btn.config(text=self._("remove_sel"))
        self._clr_all_btn.config(text=self._("clear_all"))
        self._ignore_frame.config(text=self._("ignore_files"))
        self._skip_frame.config(text=self._("skip_dirs"))
        self._save_btn.config(text=self._("save_settings"))
        self._reset_btn.config(text=self._("reset_settings"))

        # 更新選單列文字 (2) index 從 0 開始
        self._menubar.entryconfig(0, label=self._("menu_tools"))
        self._menubar.entryconfig(1, label=self._("menu_about"))
        self._menu_tools.entryconfig(0, label=self._("menu_open_log_dir"))
        self._menu_tools.entryconfig(1, label=self._("menu_open_cfg_dir"))
        self._menu_about.entryconfig(0, label=self._("about_title"))
        self._menu_about.entryconfig(2, label=self._("about_github"))
        self._menu_about.entryconfig(3, label=self._("about_releases"))
        self._menu_about.entryconfig(4, label=self._("about_sponsor"))
        self._menu_about.entryconfig(6, label=self._("about_report_bug"))
        self._menu_about.entryconfig(7, label=self._("about_contact"))
        # 右鍵選單是動態重建的，不需要在這裡更新
        try:
            self._log_ctx.entryconfig(0, label=self._("log_copy"))
            self._log_ctx.entryconfig(1, label=self._("log_select_all"))
        except Exception:
            pass

    def _on_lang_change(self, _=None):
        self._lang = LANG_ORDER[self._lang_combo.current()]
        self._apply_lang()
        # Do not leave the combobox text highlighted after a language change.
        try:
            self._lang_combo.selection_clear()
        except Exception:
            pass
        self.root.after(1, self.root.focus_set)
        if self._scan_result:
            self._redraw_trees()
        # (4) 切換語言時自動儲存設定
        self._save_settings(silent=True)
        # Re-render structured log entries in the newly selected language.
        self._rerender_log_records()

    def _redraw_trees(self):
        """重繪兩棵樹（不重新掃描）並更新計數標籤。"""
        if not self._scan_result: return
        self._fill_left_tree(self._scan_result)
        self._fill_right_tree(self._scan_result)
        total = self._count_nodes(self._scan_result)
        self._panel_left.set_count(
            self._("count_label", total=total, cands=len(self._candidates)))
        self._panel_right.set_count(
            self._("count_after", cands=len(self._candidates)))

    def _count_nodes(self, node: DirNode) -> int:
        """計算整棵樹的節點數（不含根）。"""
        return sum(1 + self._count_nodes(c) for c in node.children)

    # ── 視窗比例 / Log 高度 ───────────────────────────────────────────────────
    def _equalize_panels(self) -> None:
        """Compatibility wrapper used after scan completion.

        Older code called this method to make the two tree panels equal width.
        Layout persistence now lives in _restore_layout_settings(), so this
        wrapper restores the saved split ratios or falls back to 50/50 trees
        and about 20% log height.
        """
        self._restore_layout_settings()

    def _on_root_configure(self, event) -> None:
        """Keep saved pane ratios when the user resizes the main window."""
        if event.widget is not self.root:
            return
        size = (event.width, event.height)
        if size == getattr(self, "_last_root_size", None):
            return
        self._last_root_size = size
        if getattr(self, "_layout_after_id", None):
            try:
                self.root.after_cancel(self._layout_after_id)
            except Exception:
                pass
        self._layout_after_id = self.root.after(60, self._restore_layout_settings)
        self.root.after(180, self._restore_layout_settings)
        self.root.after(360, self._restore_layout_settings)

    def _restore_layout_settings(self) -> None:
        """Restore saved tree/log split ratios, or use professional defaults.

        Defaults:
        - Original / after-deletion tree panels: 50% / 50%
        - Log panel: about 20% of the tree area height
        """
        try:
            self.root.update_idletasks()
            d = load_settings()
            main_ratio = float(d.get("main_split_ratio", 0.70))
            tree_ratio = float(d.get("tree_split_ratio", 0.50))
            log_ratio = float(d.get("log_split_ratio", 0.80))
            main_ratio = min(0.85, max(0.45, main_ratio))
            tree_ratio = min(0.80, max(0.20, tree_ratio))
            # log_ratio is the top tree area ratio. Default 0.80 means log panel ~20%.
            # Keep the full 0.05-0.95 range so user adjustments restore exactly.
            log_ratio = min(0.95, max(0.05, log_ratio))

            main_w = self._main_paned.winfo_width()
            if main_w > 20:
                self._main_paned.sash_place(0, int(main_w * main_ratio), 0)

            tree_w = self._tree_paned.winfo_width()
            if tree_w > 20:
                self._tree_paned.sash_place(0, int(tree_w * tree_ratio), 0)

            total_h = self._v_paned.winfo_height()
            if total_h > 200:
                self._v_paned.sash_place(0, 0, int(total_h * log_ratio))
        except Exception:
            pass

    def _save_layout_settings(self) -> None:
        """Persist the current tree/log split ratios after manual sash movement."""
        try:
            d = load_settings()
            main_w = self._main_paned.winfo_width()
            if main_w > 20:
                x, _ = self._main_paned.sash_coord(0)
                d["main_split_ratio"] = min(0.95, max(0.05, x / main_w))

            tree_w = self._tree_paned.winfo_width()
            if tree_w > 20:
                x, _ = self._tree_paned.sash_coord(0)
                d["tree_split_ratio"] = min(0.95, max(0.05, x / tree_w))

            total_h = self._v_paned.winfo_height()
            if total_h > 200:
                _, y = self._v_paned.sash_coord(0)
                d["log_split_ratio"] = min(0.95, max(0.05, y / total_h))
            save_settings(d)
        except Exception:
            pass

    def _clear_layout_settings(self) -> None:
        """Remove saved window/layout geometry so Reset returns to defaults."""
        try:
            d = load_settings()
            for key in ("window_geometry", "main_split_ratio", "tree_split_ratio", "log_split_ratio"):
                d.pop(key, None)
            save_settings(d)
        except Exception:
            pass

    @staticmethod
    def _is_display_root_node(node: Optional[DirNode]) -> bool:
        """Return True only for the top display root.

        In single-root scans the selected folder itself is the display root.
        In multi-root scans FRED creates one virtual display root above the
        selected folders.  Collapse all should keep only this display root open
        so users see exactly one level below it; selected scan roots under a
        virtual root should be visible but collapsed.
        """
        return bool(node and node.is_root)

    def _tree_item_default_open(self, node: DirNode) -> bool:
        """Default open state when inserting tree items after a redraw."""
        open_state = not self._trees_collapsed_manually
        if self._trees_collapsed_manually and self._is_display_root_node(node):
            open_state = True
        return open_state

    def _set_tree_items_open(
        self,
        tree: ttk.Treeview,
        open_state: bool,
        *,
        keep_roots_open: bool = False,
        node_map: Optional[dict[str, DirNode]] = None,
    ) -> None:
        """Open or close nodes in a Treeview.

        When keep_roots_open=True, only the top display root stays open.
        This makes Collapse all show exactly one level below the root: the
        immediate children remain visible, while all deeper branches collapse.
        """
        node_map = node_map or {}

        def item_open_state(iid: str) -> bool:
            if open_state:
                return True
            if keep_roots_open:
                node = node_map.get(iid)
                if self._is_display_root_node(node):
                    return True
                if not node and tree.parent(iid) == "":
                    return True
            return False

        def visit(iid: str) -> None:
            try:
                tree.item(iid, open=item_open_state(iid))
            except Exception:
                return
            for child in tree.get_children(iid):
                visit(child)

        for top_iid in tree.get_children(""):
            visit(top_iid)

    def _expand_all_trees(self) -> None:
        """Expand both tree panels and make future redraws expanded by default."""
        self._trees_collapsed_manually = False
        self._set_tree_items_open(self._panel_left.tree, True, node_map=self._node_map_left)
        self._set_tree_items_open(self._panel_right.tree, True, node_map=self._node_map_right)

    def _collapse_all_trees(self) -> None:
        """Collapse both tree panels until the next explicit expand/action."""
        self._trees_collapsed_manually = True
        self._set_tree_items_open(
            self._panel_left.tree, False,
            keep_roots_open=True, node_map=self._node_map_left,
        )
        self._set_tree_items_open(
            self._panel_right.tree, False,
            keep_roots_open=True, node_map=self._node_map_right,
        )

    @staticmethod
    def _path_is_same_or_child(path: Path, parent: Path) -> bool:
        try:
            path.resolve().relative_to(parent.resolve())
            return True
        except Exception:
            return False

    def _open_related_branch(
        self,
        tree: ttk.Treeview,
        node_map: dict[str, DirNode],
        target_paths: list[Path],
    ) -> None:
        """Open the target branch: ancestors, target, and descendants."""
        if not target_paths:
            return
        for iid, node in node_map.items():
            try:
                node_path = node.path.resolve()
            except Exception:
                continue
            should_open = False
            for target in target_paths:
                try:
                    target_resolved = target.resolve()
                except Exception:
                    continue
                # Ancestors reveal the branch; descendants show the changed subtree.
                if (self._path_is_same_or_child(node_path, target_resolved)
                        or self._path_is_same_or_child(target_resolved, node_path)):
                    should_open = True
                    break
            if should_open:
                try:
                    tree.item(iid, open=True)
                except Exception:
                    pass

    def _expand_branches_for_paths(self, paths: list[str]) -> None:
        """Expand changed branches after protect/unprotect actions."""
        target_paths = [Path(p) for p in paths if p]
        self._open_related_branch(self._panel_left.tree, self._node_map_left, target_paths)
        self._open_related_branch(self._panel_right.tree, self._node_map_right, target_paths)

    # ── 設定存取 ──────────────────────────────────────────────────────────────
    def _get_scan_settings(self) -> ScanSettings:
        pats = [l.strip() for l in self._ignore_txt.get("1.0", tk.END).splitlines()
                if l.strip() and not l.startswith("#")]
        dirs = [l.strip() for l in self._protect_txt.get("1.0", tk.END).splitlines()
                if l.strip() and not l.startswith("#")]
        return ScanSettings(
            ignore_file_patterns=pats  or DEFAULT_IGNORE_PATTERNS.copy(),
            protected_dir_names =dirs  or DEFAULT_PROTECTED_DIRS.copy(),
            protected_paths=set(self._user_protected_paths),
            unprotected_paths=set(self._user_unprotected_paths),
            treat_zero_as_empty=self._zero_var.get(),
            ignore_hidden=self._hidden_var.get(),
            skip_system=self._system_var.get(),
            delete_empty_roots=self._delete_empty_roots_var.get(),
        )

    def _get_delete_settings(self) -> DeleteSettings:
        return DeleteSettings(mode=self._mode_var.get())

    def _load_settings(self):
        # (5) 若無設定檔，先寫入預設值再讀取
        if not CONFIG_FILE.exists():
            self._save_settings(silent=True)
        d = load_settings()
        self._zero_var.set(  d.get("treat_zero_as_empty", False))
        self._hidden_var.set(d.get("ignore_hidden",       False))
        self._system_var.set(d.get("skip_system",         True))
        self._mode_var.set(  d.get("delete_mode", "recycle" if SEND2TRASH_AVAILABLE else "permanent"))
        self._show_full_tree_var.set(d.get("show_full_tree", False))
        self._refresh_before_preview_var.set(d.get("refresh_before_preview", True))
        self._delete_empty_roots_var.set(d.get("delete_empty_roots", False))
        self._ignore_txt.delete("1.0", tk.END)
        self._ignore_txt.insert("1.0", "\n".join(d.get("ignore_patterns", DEFAULT_IGNORE_PATTERNS)))
        self._protect_txt.delete("1.0", tk.END)
        self._protect_txt.insert("1.0", "\n".join(d.get("protected_dirs", DEFAULT_PROTECTED_DIRS)))
        self._user_protected_paths = set(d.get("user_protected_paths", []))
        self._user_unprotected_paths = set(d.get("user_unprotected_paths", []))
        self._refresh_prot_listbox()
        self.root.after(100, self._refresh_config_text_scrollbars)
        lang = d.get("language", "en-US")
        self._lang = lang if lang in LANG_ORDER else "en-US"
        self._apply_lang()
        # (6) Restore a saved geometry when one exists. If no geometry exists
        # (for example after the user deletes settings.json), apply the same
        # delayed default geometry sequence used by Reset to defaults. Older
        # code only applied the immediate startup geometry before Tk finished
        # building the UI, while Reset also re-applied it after layout; that
        # made the freshly-opened default size and the reset default size differ.
        geo = d.get("window_geometry", "")
        if geo:
            try:
                self.root.geometry(geo)
            except Exception:
                pass
        else:
            self._schedule_default_window_geometry()
        self._update_config_rule_signatures()
        self.root.after(180, self._restore_layout_settings)
        self.root.after(500, self._restore_layout_settings)

    def _save_settings(self, silent: bool = False, rescan: bool = False):
        pats = [l.strip() for l in self._ignore_txt.get("1.0", tk.END).splitlines() if l.strip()]
        dirs = [l.strip() for l in self._protect_txt.get("1.0", tk.END).splitlines() if l.strip()]
        data = load_settings()
        # Legacy setting from earlier versions; FRED now always scans to the end.
        data.pop("max_depth", None)
        data.update({
            "treat_zero_as_empty" : self._zero_var.get(),
            "ignore_hidden"       : self._hidden_var.get(),
            "skip_system"         : self._system_var.get(),
            "delete_mode"         : self._mode_var.get(),
            "show_full_tree"      : self._show_full_tree_var.get(),
            "refresh_before_preview": self._refresh_before_preview_var.get(),
            "delete_empty_roots"  : self._delete_empty_roots_var.get(),
            "only_deleted"        : not self._show_full_tree_var.get(),
            "ignore_patterns"     : pats if pats else DEFAULT_IGNORE_PATTERNS,
            "protected_dirs"        : dirs if dirs else DEFAULT_PROTECTED_DIRS,
            "user_protected_paths"  : sorted(self._user_protected_paths),
            "user_unprotected_paths": sorted(self._user_unprotected_paths),
            "language"              : self._lang,
        })
        save_settings(data)
        if not silent:
            self._status(self._("settings_saved"))
        if rescan:
            self._update_config_rule_signatures()
            self._schedule_rescan_with_current_settings(delay=80)

    def _schedule_rescan_with_current_settings(self, delay: int = 120) -> None:
        """Re-scan current roots once using the latest saved settings.

        This is intentionally used for explicit user commits such as the Save
        button or pressing Enter in the multi-line rule editors.  Text typing is
        still autosaved, but the potentially expensive tree rebuild is delayed
        until the user commits the edit.
        """
        targets = list(self._scan_paths) if self._scan_paths else self._parse_entry_scan_targets()
        dirs = [p for p in targets if p.is_dir()]
        if not dirs:
            return
        self._set_scan_targets(dirs)

        def do_rescan() -> None:
            try:
                if self._scan_thread and self._scan_thread.is_alive():
                    self._cancel_ev.set()
                    self.root.after(250, do_rescan)
                    return
                self._start_scan()
            except Exception:
                pass

        self.root.after(delay, do_rescan)

    def _rules_signature(self, widget: tk.Text) -> tuple[str, ...]:
        """Return the effective non-empty, non-comment rule lines."""
        try:
            out: list[str] = []
            for line in widget.get("1.0", tk.END).splitlines():
                stripped = line.strip()
                if stripped and not stripped.startswith("#"):
                    out.append(stripped)
            return tuple(out)
        except Exception:
            return tuple()

    def _update_config_rule_signatures(self) -> None:
        """Remember the currently committed effective rule lists."""
        try:
            self._ignore_rules_signature = self._rules_signature(self._ignore_txt)
            self._protect_rules_signature = self._rules_signature(self._protect_txt)
        except Exception:
            pass

    def _schedule_save_and_rescan_from_config_text(self) -> None:
        """Save rule text and re-scan once after an explicit rule commit."""
        self._settings_rescan_job = None
        try:
            self._save_settings(silent=True)
            self._update_config_rule_signatures()
            self._schedule_rescan_with_current_settings(delay=30)
        except Exception:
            pass

    def _on_config_text_return(self, _event=None):
        """Commit multi-line rule edits on Enter without re-scanning per keystroke.

        Returning None allows Tk's normal Text widget behavior to insert the new
        line.  The actual save/re-scan is scheduled shortly afterward so the
        text buffer reflects the user's latest Enter key action.
        """
        try:
            if self._settings_rescan_job is not None:
                self.root.after_cancel(self._settings_rescan_job)
        except Exception:
            pass
        self._settings_rescan_job = self.root.after(160, self._schedule_save_and_rescan_from_config_text)
        return None

    def _on_config_text_keyrelease(self, event, widget: tk.Text, source: str) -> None:
        """Autosave text edits, but only re-scan on committed/deleting rule changes.

        Normal typing is saved to settings.json immediately but does not rebuild
        the tree, because scanning a large folder can be expensive. Pressing
        Enter commits the edit through _on_config_text_return. Deleting a whole
        effective rule line, emptying a rule line, or deleting a newline that
        merges two rule lines changes the number of effective rules; in those
        deletion cases we save and re-scan once.
        """
        try:
            self._autosave()
            self._update_text_hscroll(widget)
        except Exception:
            pass

        keysym = getattr(event, "keysym", "")
        state = int(getattr(event, "state", 0) or 0)
        is_cut = keysym.lower() == "x" and bool(state & 0x0004)
        if keysym not in {"BackSpace", "Delete"} and not is_cut:
            return

        def check_deleted_rule_line() -> None:
            try:
                new_sig = self._rules_signature(widget)
                attr = "_ignore_rules_signature" if source == "ignore" else "_protect_rules_signature"
                old_sig = getattr(self, attr, tuple())
                # Only deletion operations that change the number of effective
                # rule lines trigger a scan. Deleting a single character inside
                # a still-existing line keeps the same count and waits for Enter
                # or Save settings.
                if len(new_sig) != len(old_sig):
                    setattr(self, attr, new_sig)
                    self._schedule_save_and_rescan_from_config_text()
                else:
                    setattr(self, attr, new_sig)
            except Exception:
                pass

        self.root.after(80, check_deleted_rule_line)

    def _on_scan_affecting_option_change(self) -> None:
        """Save and re-scan after a checkbox changes scan semantics."""
        try:
            self._save_settings(silent=True)
            self._schedule_rescan_with_current_settings(delay=100)
        except Exception:
            pass

    def _schedule_rescan_after_reset(self) -> None:
        """Re-scan current roots after Reset applies default settings.

        Reset changes scan-affecting options, including zero-byte handling,
        selected-root deletion, ignored file patterns, protected folder names,
        and manual protected/unprotected path lists.  If a scan target is
        already selected, the tree views must therefore be rebuilt from the
        new default settings instead of merely changing the checkboxes.
        """
        targets = list(self._scan_paths) if self._scan_paths else self._parse_entry_scan_targets()
        dirs = [p for p in targets if p.is_dir()]
        if not dirs:
            return
        self._set_scan_targets(dirs)

        def do_rescan() -> None:
            try:
                if self._scan_thread and self._scan_thread.is_alive():
                    self._cancel_ev.set()
                    self.root.after(250, do_rescan)
                    return
                self._start_scan()
            except Exception:
                pass

        self.root.after(520, do_rescan)

    def _reset_settings(self):
        self._zero_var.set(False); self._hidden_var.set(False)
        self._system_var.set(True)
        self._show_full_tree_var.set(False)
        self._refresh_before_preview_var.set(True)
        self._delete_empty_roots_var.set(False)
        self._lang = "en-US"
        self._trees_collapsed_manually = False
        self._apply_lang()
        self._mode_var.set("recycle" if SEND2TRASH_AVAILABLE else "permanent")
        self._ignore_txt.delete("1.0", tk.END)
        self._ignore_txt.insert("1.0", "\n".join(DEFAULT_IGNORE_PATTERNS))
        self._protect_txt.delete("1.0", tk.END)
        self._protect_txt.insert("1.0", "\n".join(DEFAULT_PROTECTED_DIRS))
        self._update_config_rule_signatures()
        # (4) 清空手動保護路徑並確保儲存
        self._user_protected_paths.clear()
        self._user_unprotected_paths.clear()
        self._refresh_prot_listbox()
        self._save_settings(silent=True)
        self._clear_layout_settings()
        self._apply_default_window_geometry()
        self._schedule_default_window_geometry()
        self.root.after(50, self._restore_layout_settings)
        self.root.after(180, self._restore_layout_settings)
        self.root.after(450, self._restore_layout_settings)
        # Rebuild the current scan result after all default settings have been
        # applied and saved. This keeps the original/after trees synchronized
        # with defaults such as delete_empty_roots=False, treat_zero_as_empty=False,
        # and an empty manual protection list.
        self._schedule_rescan_after_reset()
        self._status(self._("reset_done"))

    # ── 保護路徑 ──────────────────────────────────────────────────────────────
    def _refresh_prot_listbox(self):
        self._prot_listbox.delete(0, tk.END)
        for p in sorted(self._user_protected_paths): self._prot_listbox.insert(tk.END, p)

    @staticmethod
    def _contains_path(norm_path: str, rule_path: str) -> bool:
        return norm_path == rule_path or norm_path.startswith(rule_path + os.sep)

    def _normalize_selected_paths(self, nodes: list[DirNode]) -> list[str]:
        result: list[str] = []
        seen: set[str] = set()
        for node in nodes:
            if node.is_root:
                continue
            try:
                norm = str(node.path.resolve())
            except Exception:
                continue
            if norm not in seen:
                result.append(norm)
                seen.add(norm)
        return result

    def _apply_protect_paths(self, norms: list[str]) -> None:
        if not norms:
            return
        for norm in norms:
            # A new parent-level protection applies to every descendant, so remove
            # more-specific stale protect/unprotect rules below it first.
            self._user_protected_paths = {
                p for p in self._user_protected_paths
                if not self._contains_path(p, norm)
            }
            self._user_unprotected_paths = {
                p for p in self._user_unprotected_paths
                if not self._contains_path(p, norm)
            }
            self._user_protected_paths.add(norm)
        self._refresh_prot_listbox()
        self._autosave()
        self._apply_protection_change(expand_paths=norms)
        self._log_event("protected_msg", path=", ".join(norms))

    def _apply_unprotect_paths(self, norms: list[str]) -> None:
        if not norms:
            return
        for norm in norms:
            # A new child-level unprotection applies to that whole child subtree.
            # Protected descendants are removed; protected ancestors are preserved
            # and overridden by this more-specific unprotect rule.
            self._user_protected_paths = {
                p for p in self._user_protected_paths
                if not self._contains_path(p, norm)
            }
            self._user_unprotected_paths = {
                p for p in self._user_unprotected_paths
                if not self._contains_path(p, norm)
            }
            self._user_unprotected_paths.add(norm)
        self._refresh_prot_listbox()
        self._autosave()
        self._apply_protection_change(expand_paths=norms)
        self._log_event("unprotected_msg", path=", ".join(norms))

    def _protect_selected(self):
        norms = self._normalize_selected_paths(self._selected_left_nodes())
        self._apply_protect_paths(norms)
        if norms:
            self._status(self._("protected_msg", path=", ".join(norms)))

    def _unprotect_selected(self):
        norms = self._normalize_selected_paths(self._selected_left_nodes())
        self._apply_unprotect_paths(norms)
        if norms:
            self._status(self._("unprotected_msg", path=", ".join(norms)))

    def _remove_protection_from_list(self):
        sel = self._prot_listbox.curselection()
        if not sel:
            return
        norms = [self._prot_listbox.get(i) for i in sel]
        self._apply_unprotect_paths(norms)
        self._status(self._("unprotected_msg", path=", ".join(norms)))

    def _clear_all_protections(self):
        if not self._user_protected_paths and not self._user_unprotected_paths: return
        if messagebox.askyesno("FRED", self._("confirm_clear_prot")):
            self._user_protected_paths.clear()
            self._user_unprotected_paths.clear()
            self._refresh_prot_listbox()
            self._autosave()
            self._apply_protection_change()

    def _apply_protection_change(self, expand_paths: Optional[list[str]] = None):
        """Recompute protection state and deletion candidates without touching disk."""
        if not self._scan_result: return
        recompute_protection(
            self._scan_result,
            self._user_protected_paths,
            self._user_unprotected_paths,
        )
        self._candidates = collect_candidates(self._scan_result)
        self._redraw_trees()
        if expand_paths:
            self._expand_branches_for_paths(expand_paths)
        if self._candidates:
            self._apply_btn_state(self._preview_btn, enabled=True)
            self._apply_btn_state(self._delete_btn,  enabled=True)
        else:
            self._apply_btn_state(self._preview_btn, enabled=False)
            self._apply_btn_state(self._delete_btn,  enabled=False)

    # ── 事件 ──────────────────────────────────────────────────────────────────
    def _browse(self):
        d = filedialog.askdirectory(title=self._("scan_dir"))
        if d:
            self._set_scan_targets([Path(d)])
            self._start_scan()

    def _parse_path_list_text(self, raw: str) -> list[Path]:
        """Parse one or more paths from a drag/drop payload or entry text.

        Supports Tcl/Tk DND lists, brace-wrapped Windows paths, semicolon/newline
        separated paths, and simple whitespace-separated path lists.
        """
        raw = (raw or "").strip()
        if not raw:
            return []

        try:
            items = [str(x).strip().strip('"') for x in self.root.tk.splitlist(raw)]
            if len(items) > 1:
                return [Path(x) for x in items if x]
            if len(items) == 1 and items[0] != raw and Path(items[0]).exists():
                return [Path(items[0])]
        except Exception:
            pass

        if ";" in raw or "\n" in raw:
            parts = [p.strip().strip('{}').strip('"')
                     for p in raw.replace("\n", ";").split(";") if p.strip()]
            return [Path(p) for p in parts]

        import re
        braced = [m.strip().strip('"') for m in re.findall(r"\{([^{}]+)\}", raw)]
        if braced:
            return [Path(p) for p in braced if p]

        stripped = raw.strip('{}').strip('"')
        if Path(stripped).exists():
            return [Path(stripped)]

        tokens = raw.split()
        if len(tokens) > 1:
            result: list[Path] = []
            i = 0
            while i < len(tokens):
                best = None
                best_j = i
                for j in range(i, len(tokens)):
                    candidate = " ".join(tokens[i:j + 1]).strip('{}').strip('"')
                    if Path(candidate).exists():
                        best = candidate
                        best_j = j
                if best is not None:
                    result.append(Path(best))
                    i = best_j + 1
                else:
                    result.append(Path(tokens[i].strip('{}').strip('"')))
                    i += 1
            return result

        return [Path(stripped)]

    def _format_scan_targets(self, paths: list[Path]) -> str:
        return "; ".join(str(p) for p in paths)

    def _set_scan_targets(self, paths: list[Path]) -> None:
        clean: list[Path] = []
        seen: set[str] = set()
        for p in paths:
            try:
                rp = p.resolve()
            except Exception:
                rp = p
            key = str(rp).lower() if os.name == "nt" else str(rp)
            if key not in seen:
                clean.append(p)
                seen.add(key)
        self._scan_paths = clean
        self._scan_path = clean[0] if clean else None
        self._path_var.set(self._format_scan_targets(clean))

    def _parse_entry_scan_targets(self) -> list[Path]:
        return self._parse_path_list_text(self._path_var.get())

    def _on_drop(self, event):
        items = self._parse_path_list_text(event.data)
        dirs = [p for p in items if p.is_dir()]
        files = [p for p in items if p.exists() and not p.is_dir()]
        missing = [p for p in items if not p.exists()]
        if not dirs:
            if files:
                messagebox.showerror("FRED", self._("drop_files_only", paths="\n".join(map(str, files[:10]))))
            elif missing:
                messagebox.showerror("FRED", self._("drop_missing_paths", paths="\n".join(map(str, missing[:10]))))
            return
        if files or missing:
            self._log_event("drop_ignored_items", count=len(files) + len(missing))
        self._set_scan_targets(dirs)
        self._start_scan()

    def _on_left_right_click(self, event):
        iid = self._panel_left.tree.identify_row(event.y)
        if not iid: return
        if iid not in self._panel_left.tree.selection():
            self._panel_left.tree.selection_set(iid)
        nodes = self._selected_left_nodes(include_root=True)
        if not nodes: return

        editable = [n for n in nodes if not n.is_root]
        self._ctx.delete(0, tk.END)
        if editable:
            protected_flags = [bool(n.protected or n.user_protected) for n in editable]
            if not all(protected_flags):
                self._ctx.add_command(label=self._("ctx_protect"),
                                      command=self._protect_selected)
            if any(protected_flags):
                self._ctx.add_command(label=self._("ctx_unprotect"),
                                      command=self._unprotect_selected)
            self._ctx.add_separator()
        self._ctx.add_command(label=self._("ctx_open"),    command=self._open_selected)
        self._ctx.add_command(label=self._("ctx_copy_path"), command=self._copy_path)
        self._ctx.tk_popup(event.x_root, event.y_root)

    def _on_left_double(self, _=None):
        node = self._selected_left_node()
        if node: _open_in_explorer(node.path)

    def _on_toggle_full_tree(self):
        # The left tree is updated live while deletion is running.  Redrawing it
        # during deletion would rebuild the Treeview and lose the per-node
        # deleted/protected/candidate markings that are being applied in order.
        if self._delete_in_progress:
            return
        if self._scan_result:
            self._redraw_trees()

    def _on_delete_empty_roots_change(self):
        """Backward-compatible alias for older bindings."""
        self._on_scan_affecting_option_change()

    def _on_toggle_only_deleted(self):
        # Backward-compatible alias for older bindings/settings.
        self._on_toggle_full_tree()

    def _open_selected(self):
        node = self._selected_left_node()
        if node: _open_in_explorer(node.path)

    def _copy_path(self):
        nodes = self._selected_left_nodes(include_root=True)
        if nodes:
            self.root.clipboard_clear()
            self.root.clipboard_append("\n".join(str(n.path) for n in nodes))
            self._status(self._("path_copied"))

    def _selected_left_nodes(self, include_root: bool = False) -> list[DirNode]:
        result: list[DirNode] = []
        for iid in self._panel_left.tree.selection():
            node = self._node_map_left.get(iid)
            if node and (include_root or not node.is_root):
                result.append(node)
        return result

    def _selected_left_node(self) -> Optional[DirNode]:
        sel = self._panel_left.tree.selection()
        return self._node_map_left.get(sel[0]) if sel else None

    # ── 掃描 ──────────────────────────────────────────────────────────────────
    def _start_scan(self, after_scan_action: Optional[str] = None):
        if after_scan_action:
            self._pending_after_scan_action = after_scan_action
        targets = list(self._scan_paths) if self._scan_paths else self._parse_entry_scan_targets()
        if not targets:
            messagebox.showwarning("FRED", self._("path_empty_warn")); return
        dirs = [p for p in targets if p.is_dir()]
        files = [p for p in targets if p.exists() and not p.is_dir()]
        missing = [p for p in targets if not p.exists()]
        if not dirs:
            if files:
                messagebox.showerror("FRED", self._("drop_files_only", paths="\n".join(map(str, files[:10]))))
            else:
                messagebox.showerror("FRED", self._("path_missing", path="\n".join(map(str, missing[:10] or targets[:10]))))
            return
        if len(dirs) != len(targets):
            self._log_event("drop_ignored_items", count=len(targets) - len(dirs))
        self._set_scan_targets(dirs)

        self._cancel_ev.clear()
        self._scan_result = None; self._candidates = []
        self._node_map_left = {}
        self._node_map_right = {}
        self._iid_map_left = {}
        self._iid_map_right = {}
        self._panel_left.clear(); self._panel_right.clear()
        self._apply_btn_state(self._scan_btn,    enabled=False)
        self._apply_btn_state(self._cancel_btn,  enabled=True)
        self._apply_btn_state(self._preview_btn, enabled=False)
        self._apply_btn_state(self._delete_btn,  enabled=False)
        label = self._format_scan_targets(dirs)
        self._status(self._("scanning") + label)

        settings = self._get_scan_settings()
        def work():
            try:
                if len(dirs) == 1:
                    sc = Scanner(
                        root=dirs[0], settings=settings, cancel_ev=self._cancel_ev,
                        on_progress=lambda s: self._ui_queue.put(("progress", s)),
                        on_error=lambda msg: self._ui_queue.put(("scan_err_notify", msg)),
                    )
                    rn = sc.run()
                    self._ui_queue.put(("scan_done", (rn, sc.candidates,
                                                       sc.total_scanned, sc.total_errors)))
                else:
                    virtual = DirNode(path=Path(self._("multi_root_label")), depth=0, is_root=True)
                    total = 0
                    errors = 0
                    for p in dirs:
                        self._cancel_ev.is_set() and (_ for _ in ()).throw(InterruptedError("cancelled"))
                        sc = Scanner(
                            root=p, settings=settings, cancel_ev=self._cancel_ev,
                            on_progress=lambda s: self._ui_queue.put(("progress", s)),
                            on_error=lambda msg: self._ui_queue.put(("scan_err_notify", msg)),
                        )
                        child = sc.run(as_child_root=True)
                        virtual.children.append(child)
                        total += sc.total_scanned
                        errors += sc.total_errors
                    _reset_candidates(virtual)
                    _find_candidates_inplace(virtual)
                    cands = collect_candidates(virtual)
                    self._ui_queue.put(("scan_done", (virtual, cands, total, errors)))
            except InterruptedError:
                self._ui_queue.put(("scan_cancelled", None))
            except Exception:
                self._ui_queue.put(("scan_error", traceback.format_exc()))
        self._scan_thread = threading.Thread(target=work, daemon=True)
        self._scan_thread.start()

    def _cancel(self):
        self._cancel_ev.set(); self._apply_btn_state(self._cancel_btn, enabled=False)
        self._status(self._("stopping"))
        if getattr(self, "_delete_in_progress", False):
            self._log_event("delete_cancel_requested")

    # ── 樹狀顯示 ──────────────────────────────────────────────────────────────
    def _node_label(self, node: DirNode, for_left: bool) -> tuple:
        name = node.path.name or str(node.path)
        if for_left and node.is_candidate:
            return f"🗑 {name}  {self._('tag_del_whole')}", "candidate", True
        if node.is_root:         return f"📁 {name}  {self._('tag_root')}",        "root",         True
        if node.user_protected:  return f"🔒 {name}  {self._('tag_manual_prot')}", "user_protect", False
        if node.protected:       return f"🔒 {name}  {self._('tag_protected')}",   "protected",    False
        if node.skipped:         return f"⏭ {name}  {self._('tag_skipped')}",      "skipped",      False
        if node.error:           return f"⚠ {name}  {self._('tag_error')}",        "error",        False
        if node.is_empty:        return f"📂 {name}", "empty",      True
        return f"📁 {name}", "normal" if for_left else "after_keep", True

    def _fill_left_tree(self, root_node: DirNode):
        t = self._panel_left.tree
        t.delete(*t.get_children())
        self._node_map_left = {}
        self._iid_map_left  = {}   # (9) node id → iid
        self._insert_left("", root_node, only_del=not self._show_full_tree_var.get())

    def _insert_left(self, parent_iid: str, node: DirNode, only_del: bool) -> Optional[str]:
        if only_del and not node.is_root and not self._subtree_has_candidate(node):
            return None
        label, tag, _ = self._node_label(node, for_left=True)
        open_state = self._tree_item_default_open(node)
        iid = self._panel_left.tree.insert(parent_iid, tk.END,
                                           text=label, tags=(tag,), open=open_state)
        self._node_map_left[iid] = node
        self._iid_map_left[id(node)] = iid   # (9)
        if node.is_candidate and only_del: return iid
        for child in node.children: self._insert_left(iid, child, only_del)
        return iid

    def _subtree_has_candidate(self, node: DirNode) -> bool:
        if node.is_candidate: return True
        return any(self._subtree_has_candidate(c) for c in node.children)

    def _fill_right_tree(self, root_node: DirNode):
        t = self._panel_right.tree
        t.delete(*t.get_children())
        self._node_map_right = {}
        self._iid_map_right = {}
        after = build_after_tree(root_node)
        # Show a selected scan root even when all of its child folders would be
        # deleted but the root itself is intentionally preserved.  Only a purely
        # virtual multi-root container with no remaining children, or a deleted
        # root (after is None), should display the "nothing remains" message.
        if after and (after.children or after.is_scan_root or not after.is_root):
            self._insert_right("", after)
        else:
            t.insert("", tk.END, text=self._("no_remaining_structure"), tags=("skipped",), open=True)

    def _insert_right(self, parent_iid: str, node: DirNode):
        t = self._panel_right.tree
        label, tag, _ = self._node_label(node, for_left=False)
        iid = t.insert(parent_iid, tk.END, text=label, tags=(tag,),
                       open=self._tree_item_default_open(node))
        self._node_map_right[iid] = node
        self._iid_map_right[id(node)] = iid
        for child in node.children: self._insert_right(iid, child)

    # ── 刪除流程 ──────────────────────────────────────────────────────────────
    @staticmethod
    def _preview_norm_path(path: str) -> str:
        """Normalize path strings for preview-report comparisons.

        The preview report may be rendered before or after deletion, so this
        intentionally avoids Path.resolve(), which can fail after a folder is
        removed.
        """
        text = str(path).strip().strip('\"')
        text = os.path.normpath(text).rstrip("\\/")
        return os.path.normcase(text).lower()

    def _build_preview_report_from_paths(
        self,
        paths: list[str],
        mode: str,
        scan_root: str,
        root_paths: Optional[list[str]] = None,
    ) -> str:
        """Build a preview report in the current UI language from stable path data."""
        mode_str = self._("del_mode_recycle") if mode == "recycle" else self._("del_mode_perm")
        lines = [
            self._("preview_report_title", ver=APP_VERSION),
            self._("preview_scan_root", path=scan_root),
            self._("preview_del_mode", mode=mode_str),
            self._("preview_cand_count", n=len(paths)),
            "=" * 70, "",
            self._("preview_will_del"),
        ]
        for i, path in enumerate(paths, 1):
            lines.append(f"  {i:4}. {path}")

        # The preserved-root section must reflect optional scan-root deletion.
        # When the selected root itself is a candidate, it is not preserved.
        # This also supports multi-root scans: only roots not listed as
        # deletion candidates are shown as preserved.
        candidate_norms = {self._preview_norm_path(path) for path in paths}
        if root_paths is None:
            root_paths = [p.strip() for p in scan_root.split(";") if p.strip()] if scan_root else []
        preserved_roots = [
            root for root in root_paths
            if self._preview_norm_path(root) not in candidate_norms
        ]

        lines += ["", "=" * 70, "", self._("preview_after")]
        if preserved_roots:
            for root in preserved_roots:
                lines.append(self._("preview_root_keep", path=root))
        else:
            lines.append(f"  {self._('no_remaining_structure')}")
        return "\n".join(lines)

    def _preview_root_paths(self) -> list[str]:
        roots = self._scan_paths or ([self._scan_path] if self._scan_path else [])
        return [str(p) for p in roots if p]

    def _build_preview_report(self, candidates: list) -> str:
        """產生預覽報告文字（供寫入 log 及預覽視窗共用）。"""
        paths = [str(node.path) for node in candidates]
        root_paths = self._preview_root_paths()
        return self._build_preview_report_from_paths(
            paths,
            self._get_delete_settings().mode,
            self._format_scan_targets([Path(p) for p in root_paths]),
            root_paths=root_paths,
        )

    def _log_preview_report(self, candidates: list) -> None:
        """Store a structured preview report so it can re-render after language changes."""
        root_paths = self._preview_root_paths()
        self._log_event(
            "preview_report",
            paths=[str(node.path) for node in candidates],
            mode=self._get_delete_settings().mode,
            scan_root=self._format_scan_targets([Path(p) for p in root_paths]),
            root_paths=root_paths,
        )

    def _show_current_preview(self):
        """Show a preview for the latest scan result."""
        if not self._candidates:
            messagebox.showinfo("FRED", self._("no_candidates")); return
        report = self._build_preview_report(self._candidates)
        self._log_preview_report(list(self._candidates))
        self._show_preview_window(list(self._candidates), report)

    def _preview_delete(self):
        """Preview button: optionally refresh the scan, then show the preview."""
        if self._scan_thread and self._scan_thread.is_alive():
            return
        if self._refresh_before_preview_var.get() or self._scan_result is None:
            self._start_scan(after_scan_action="preview")
        else:
            self._show_current_preview()

    def _confirm_delete_all(self):
        """Main-window Delete button: always opens Preview first."""
        self._preview_delete()

    def _show_preview_window(self, candidates: list, report: str):
        """預覽視窗（只從「預覽刪除」按鈕進入）。"""
        win = tk.Toplevel(self.root)
        win.title(self._("preview_title"))
        win.geometry("960x640"); win.minsize(700, 450)
        win.transient(self.root); win.grab_set()

        hdr = tk.Frame(win, bg="#fffbe6", pady=8, padx=12)
        hdr.pack(fill=tk.X)
        tk.Label(hdr, text=self._("preview_header"),
                 bg="#fffbe6", fg="#664400", justify="left", font=("", 9)).pack(anchor="w")

        txt = scrolledtext.ScrolledText(win, wrap=tk.NONE, font=("Consolas", 9), state=tk.DISABLED)
        txt.pack(fill=tk.BOTH, expand=True, padx=10, pady=8)
        txt.configure(state=tk.NORMAL); txt.insert("1.0", report); txt.configure(state=tk.DISABLED)

        btn_row = tk.Frame(win, bg=CLR_PANEL, pady=8, padx=12)
        btn_row.pack(fill=tk.X, side=tk.BOTTOM)

        def copy_report():
            win.clipboard_clear(); win.clipboard_append(report)
        def do_delete():
            dsettings = self._get_delete_settings()
            if dsettings.mode == "permanent":
                ok = messagebox.askyesno(
                    self._("permanent_delete_warning_title"),
                    self._("permanent_delete_warning"),
                    parent=win,
                )
                if not ok:
                    return
            win.destroy(); self._execute_delete(candidates, dsettings)

        tk.Button(btn_row, text=self._("copy_report"), command=copy_report,
                  bg="#888", fg="white", relief=tk.FLAT, padx=8).pack(side=tk.LEFT)
        tk.Button(btn_row, text=self._("cancel"), command=win.destroy,
                  bg="#aaa", fg="white", relief=tk.FLAT, padx=8).pack(side=tk.RIGHT, padx=4)
        tk.Button(btn_row, text=self._("confirm_delete"), command=do_delete,
                  bg="#cc2200", fg="white", relief=tk.FLAT,
                  padx=14, font=("", 9, "bold")).pack(side=tk.RIGHT)

    # ── 刪除前安全驗證 ───────────────────────────────────────────────────────
    @staticmethod
    def _check_empty_recursive(path: Path, s: ScanSettings) -> bool:
        """Conservative pre-deletion validation.

        This re-checks a candidate immediately before deleting it so FRED
        does not remove a directory that changed after the scan finished.
        The function intentionally returns False on uncertainty.
        """
        try:
            if path.is_symlink():
                return False
            if not path.is_dir():
                return False
            if _is_reparse(path):
                return False
            if _is_user_protected_path(path, s.protected_paths, s.unprotected_paths):
                return False
            if _match_dir_name(path, s.protected_dir_names):
                return False
            if s.ignore_hidden and _is_hidden(path):
                return False
            if s.skip_system and _is_system(path):
                return False

            with os.scandir(path) as it:
                for e in it:
                    ep = Path(e.path)
                    try:
                        if e.is_symlink():
                            return False
                        if e.is_dir(follow_symlinks=False):
                            if not FREDApp._check_empty_recursive(ep, s):
                                return False
                            continue
                        if e.is_file(follow_symlinks=False):
                            if _match_file(e.name, s.ignore_file_patterns):
                                continue
                            if s.treat_zero_as_empty:
                                try:
                                    if e.stat(follow_symlinks=False).st_size == 0:
                                        continue
                                except Exception:
                                    return False
                            return False
                        return False
                    except Exception:
                        return False
            return True
        except Exception:
            return False

    def _set_delete_in_progress(self, active: bool) -> None:
        """Enter/leave live deletion mode.

        While folders are being deleted, the left tree is used as a progress
        display.  Scan-display options that rebuild that tree are disabled until
        deletion completes so the live deleted markers are not lost mid-run.
        """
        self._delete_in_progress = bool(active)
        try:
            self._show_full_tree_chk.config(state=(tk.DISABLED if active else tk.NORMAL))
        except Exception:
            pass

    def _visible_tree_items(self, tree: ttk.Treeview, parent: str = "") -> list[str]:
        """Return Treeview item IDs in the order currently visible on screen."""
        items: list[str] = []
        for iid in tree.get_children(parent):
            items.append(iid)
            try:
                is_open = bool(tree.item(iid, "open"))
            except Exception:
                is_open = False
            if is_open:
                items.extend(self._visible_tree_items(tree, iid))
        return items

    def _scroll_left_tree_to_iid_center(self, iid: str) -> None:
        """Scroll the original-structure tree so a live deletion item is centered.

        ttk.Treeview.see() only guarantees visibility and often leaves the item
        stuck at the top or bottom edge.  This helper estimates the visible row
        count and moves the yview so the current deletion target appears near
        the middle when there is enough content above and below it.
        """
        tree = self._panel_left.tree
        try:
            items = self._visible_tree_items(tree)
            if iid not in items:
                tree.see(iid)
                return
            idx = items.index(iid)
            row_h = 20
            try:
                bbox = tree.bbox(iid)
                if bbox and bbox[3] > 0:
                    row_h = max(12, int(bbox[3]))
            except Exception:
                pass
            visible_rows = max(1, int(tree.winfo_height() / row_h))
            if len(items) <= visible_rows:
                tree.see(iid)
                return
            target_top = max(0, idx - visible_rows // 2)
            max_top = max(1, len(items) - visible_rows)
            fraction = min(1.0, max(0.0, target_top / max_top))
            tree.yview_moveto(fraction)
            tree.see(iid)
        except Exception:
            try:
                tree.see(iid)
            except Exception:
                pass

    @staticmethod
    def _format_elapsed(seconds: float) -> str:
        """Return a compact, log-friendly elapsed-time string."""
        seconds = max(0.0, float(seconds))
        if seconds < 60:
            return f"{seconds:.1f} s"
        minutes, sec = divmod(seconds, 60)
        if minutes < 60:
            return f"{int(minutes)} min {sec:.1f} s"
        hours, minutes = divmod(int(minutes), 60)
        return f"{hours} h {minutes} min {sec:.1f} s"

    def _execute_delete(self, candidates: list, dsettings: DeleteSettings):
        if dsettings.mode == "recycle" and not SEND2TRASH_AVAILABLE:
            messagebox.showerror("FRED", self._("recycle_missing")); return
        safe = []
        roots = self._scan_paths or ([self._scan_path] if self._scan_path else [])
        resolved_roots = []
        for r in roots:
            try:
                resolved_roots.append(r.resolve())
            except Exception:
                pass
        for node in candidates:
            try:
                rp = node.path.resolve()
                if any((rp == root or root in rp.parents) for root in resolved_roots):
                    safe.append(node)
                else:
                    self._log_event("skip_not_under_root", path=str(node.path))
            except Exception:
                self._log_event("skip_not_under_root", path=str(node.path))
        if not safe: messagebox.showerror("FRED", self._("no_safe_nodes")); return

        self._cancel_ev.clear()
        self._set_delete_in_progress(True)
        self._apply_btn_state(self._scan_btn,    enabled=False)
        self._apply_btn_state(self._cancel_btn,  enabled=True)
        self._apply_btn_state(self._preview_btn, enabled=False)
        self._apply_btn_state(self._delete_btn,  enabled=False)

        total_n  = len(safe)
        scan_settings = self._get_scan_settings()
        ok_fail  = [0, 0]   # [ok, fail]
        self._delete_started_at = time.perf_counter()
        mode_label = self._("del_mode_recycle") if dsettings.mode == "recycle" else self._("del_mode_perm")
        self._log_event("del_started", total=total_n, mode=mode_label)

        def _do_one(node: DirNode, idx: int):
            try:
                self._ui_queue.put(("del_current_node", node))
                self._ui_queue.put(("del_progress_msg",
                                    self._("del_progress", i=idx, n=total_n, path=node.path)))
                if not node.path.exists():
                    self._ui_queue.put(("del_ok_node", (node, f"{node.path} [gone]")))
                    ok_fail[0] += 1
                    return
                if not self._check_empty_recursive(node.path, scan_settings):
                    self._ui_queue.put(("del_fail",
                                        f"[{idx}/{total_n}] {node.path}: skipped; no longer empty or protected"))
                    ok_fail[1] += 1
                    return
                if dsettings.mode == "recycle":
                    _send2trash(str(node.path))
                else:
                    shutil.rmtree(node.path, ignore_errors=False)
                self._ui_queue.put(("del_ok_node", (node, str(node.path))))
                ok_fail[0] += 1
            except Exception as exc:
                self._ui_queue.put(("del_fail", f"[{idx}/{total_n}] {node.path}: {exc}"))
                ok_fail[1] += 1

        def work():
            # Sequential deletion is intentional.  The top-level subtree strategy
            # provides the real speedup while keeping disk I/O predictable.
            # Stop is cooperative: the current send2trash/rmtree call is allowed
            # to finish, then the remaining candidates are left untouched.
            processed = 0
            cancelled = False
            for idx, node in enumerate(safe, 1):
                if self._cancel_ev.is_set():
                    cancelled = True
                    break
                _do_one(node, idx)
                processed = idx
                if self._cancel_ev.is_set():
                    cancelled = True
                    break
            if cancelled:
                remaining = max(0, total_n - processed)
                self._ui_queue.put(("del_cancelled_done", (ok_fail[0], ok_fail[1], remaining)))
            else:
                self._ui_queue.put(("del_done", (ok_fail[0], ok_fail[1])))

        threading.Thread(target=work, daemon=True).start()

    def _finish_delete_run(self, ok: int, fail: int, cancelled: bool = False, remaining: int = 0) -> None:
        """Restore UI state and rescan after a deletion run finishes or is stopped."""
        elapsed = self._format_elapsed(
            time.perf_counter() - self._delete_started_at
            if self._delete_started_at is not None else 0.0
        )
        self._delete_started_at = None
        self._set_delete_in_progress(False)
        self._apply_btn_state(self._cancel_btn, enabled=False)
        if cancelled:
            msg = self._("del_cancelled_timed", ok=ok, fail=fail, remaining=remaining, elapsed=elapsed)
            self._status(msg)
            self._log_event("del_cancelled_timed", ok=ok, fail=fail, remaining=remaining, elapsed=elapsed)
            self._save_log()
            messagebox.showinfo("FRED", msg)
        else:
            msg = self._("del_done_timed", ok=ok, fail=fail, elapsed=elapsed)
            self._status(msg); self._log_event("del_done_timed", ok=ok, fail=fail, elapsed=elapsed)
            self._save_log()
            if fail: messagebox.showwarning("FRED", msg + "\n\n" + self._("del_fail_warn"))
            else:    messagebox.showinfo("FRED", self._("del_success_timed", ok=ok, elapsed=elapsed))
        self._log_event("rescan_after_del")
        remaining_roots = [p for p in self._scan_paths if p.exists() and p.is_dir()]
        if remaining_roots:
            self._set_scan_targets(remaining_roots)
            self.root.after(800, self._start_scan)
        else:
            self._set_scan_targets([])
            self._scan_result = DirNode(path=Path(self._("multi_root_label")), depth=0, is_root=True)
            self._candidates = []
            self._fill_left_tree(self._scan_result)
            self._fill_right_tree(self._scan_result)
            self._panel_left.set_count(self._("count_label", total=0, cands=0))
            self._panel_right.set_count(self._("count_after", cands=0))
            self._apply_btn_state(self._preview_btn, enabled=False)
            self._apply_btn_state(self._delete_btn, enabled=False)

    # ── 輪詢 ──────────────────────────────────────────────────────────────────
    def _poll(self):
        try:
            while True:
                kind, payload = self._ui_queue.get_nowait()
                if kind == "progress":
                    self._status(self._("scanning") + payload)
                elif kind == "scan_done":
                    rn, cands, total, errors = payload
                    self._scan_result = rn; self._candidates = cands
                    self._last_scan_total  = total        # (2) 儲存以供語言切換時恢復
                    self._last_scan_errors = errors
                    self._apply_btn_state(self._scan_btn,   enabled=True)
                    self._apply_btn_state(self._cancel_btn, enabled=False)
                    if cands:
                        self._apply_btn_state(self._preview_btn, enabled=True)
                        self._apply_btn_state(self._delete_btn,  enabled=True)
                    self._fill_left_tree(rn)
                    self._fill_right_tree(rn)
                    self._panel_left.set_count(
                        self._("count_label", total=total, cands=len(cands)))
                    self._panel_right.set_count(
                        self._("count_after", cands=len(cands)))
                    msg = self._("scan_done", total=total, cands=len(cands))
                    if errors: msg += self._("scan_done_err", errors=errors)
                    self._status(msg); self._log_event("scan_done", total=total, cands=len(cands))
                    if errors: self._log_event("scan_done_err", errors=errors)
                    self.root.after(50, self._equalize_panels)
                    pending = self._pending_after_scan_action
                    self._pending_after_scan_action = None
                    if pending == "preview":
                        self.root.after(50, self._show_current_preview)
                elif kind == "scan_cancelled":
                    self._pending_after_scan_action = None
                    self._apply_btn_state(self._scan_btn,   enabled=True)
                    self._apply_btn_state(self._cancel_btn, enabled=False)
                    self._status(self._("scan_cancelled"))
                    self._log_event("scan_cancelled")
                elif kind == "scan_error":
                    self._pending_after_scan_action = None
                    self._apply_btn_state(self._scan_btn,   enabled=True)
                    self._apply_btn_state(self._cancel_btn, enabled=False)
                    self._status(self._("scan_failed"))
                    self._log_append(payload)
                    messagebox.showerror(self._("scan_failed"), payload)
                elif kind == "update_available":   # (4) 更新提示
                    self._show_update_dialog(payload)
                elif kind == "scan_err_notify":    # (5) 掃描錯誤通知
                    # Scan errors are written to the session log only.  Do not
                    # interrupt long scans with repeated pop-up dialogs.
                    self._log_event("scan_error_log", message=payload)
                elif kind == "del_current_node":
                    node = payload
                    nid = id(node)
                    if nid in self._iid_map_left:
                        iid = self._iid_map_left[nid]
                        try:
                            self._panel_left.tree.selection_set(iid)
                            self._panel_left.tree.focus(iid)
                        except Exception:
                            pass
                        self._scroll_left_tree_to_iid_center(iid)
                elif kind == "del_progress_msg":
                    self._status(payload)
                elif kind == "del_ok_node":
                    node, msg = payload
                    self._log_event("del_ok_path", path=msg)
                    # (9) 實時更新左樹：把已刪除的節點標成灰色
                    nid = id(node)
                    if nid in self._iid_map_left:
                        iid = self._iid_map_left[nid]
                        name = node.path.name or str(node.path)
                        deleted_label = f"✓ {name}  {self._('node_deleted')}"
                        try:
                            self._panel_left.tree.item(
                                iid, text=deleted_label, tags=("deleted",))
                            self._scroll_left_tree_to_iid_center(iid)
                        except Exception:
                            pass
                elif kind == "del_ok":
                    self._log_event("del_ok_path", path=payload)
                elif kind == "del_fail":
                    self._log_event("del_fail_path", path=payload)
                elif kind == "del_cancelled_done":
                    ok, fail, remaining = payload
                    self._finish_delete_run(ok, fail, cancelled=True, remaining=remaining)
                elif kind == "del_done":
                    ok, fail = payload
                    self._finish_delete_run(ok, fail, cancelled=False)
        except queue.Empty:
            pass
        self.root.after(80, self._poll)

    # ── Log 儲存 ──────────────────────────────────────────────────────────────
    def _ensure_session_log_path(self) -> Optional[Path]:
        """Create exactly one timestamped log path for this application session."""
        try:
            LOG_DIR.mkdir(parents=True, exist_ok=True)
            if self._current_log_path is None:
                ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
                self._current_log_path = LOG_DIR / f"FRED_{ts}.log"
            return self._current_log_path
        except Exception:
            return None

    def _write_current_log_file(self) -> Optional[Path]:
        """Persist the visible log text to the current session log file."""
        try:
            path = self._ensure_session_log_path()
            if path is None:
                return None
            content = self._log.get("1.0", tk.END)
            path.write_text(content, encoding="utf-8")
            return path
        except Exception:
            return None

    def _save_log(self) -> Optional[Path]:
        """Compatibility wrapper: update and return the current session log file."""
        return self._write_current_log_file()

    def _init_session_log(self) -> None:
        """Log application startup and tell the user where the session log is saved."""
        path = self._ensure_session_log_path()
        if path is not None:
            self._log_event("app_started", path=str(path))

    # ── 開啟資料夾 ────────────────────────────────────────────────────────────
    def _open_log_dir(self):
        try:
            LOG_DIR.mkdir(parents=True, exist_ok=True)
            _open_in_explorer(LOG_DIR)
        except Exception as e:
            messagebox.showerror("FRED", str(e))

    def _open_cfg_dir(self):
        try:
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            _open_in_explorer(CONFIG_DIR)
        except Exception as e:
            messagebox.showerror("FRED", str(e))

    # ── About 視窗 ────────────────────────────────────────────────────────────
    def _show_about(self):
        win = tk.Toplevel(self.root)
        win.title(self._("about_title"))
        win.geometry("520x460")
        win.resizable(False, False)
        win.transient(self.root)
        win.grab_set()

        # 標題區
        hdr = tk.Frame(win, bg="#1a5fa8", pady=16)
        hdr.pack(fill=tk.X)
        tk.Label(hdr, text=APP_NAME, bg="#1a5fa8", fg="white",
                 font=("", 14, "bold")).pack()
        tk.Label(hdr, text=f"({APP_SHORT})  v{APP_VERSION}", bg="#1a5fa8", fg="#ccddf5",
                 font=("", 10)).pack()

        info = tk.Frame(win, bg="white", padx=24, pady=16)
        info.pack(fill=tk.BOTH, expand=True)

        def _make_row(parent, label_text, value_text,
                      link_url=None, link_command=None):
            """建立一個資訊列，value 可選擇性帶超連結。"""
            row = tk.Frame(parent, bg="white")
            row.pack(fill=tk.X, pady=3)
            tk.Label(row, text=f"{label_text}:", bg="white", width=10,
                     anchor="e", font=("", 9, "bold"), fg="#555").pack(side=tk.LEFT)
            if link_url or link_command:
                cmd = link_command or (lambda u=link_url: webbrowser.open(u))
                lbl = tk.Label(row, text=value_text, bg="white", anchor="w",
                               font=("", 9, "underline"), fg="#1a5fa8", cursor="hand2")
                lbl.pack(side=tk.LEFT, padx=6)
                lbl.bind("<Button-1>", lambda _: cmd())
            else:
                tk.Label(row, text=value_text, bg="white", anchor="w",
                         font=("", 9), fg="#222").pack(side=tk.LEFT, padx=6)

        # (1) Author：純文字
        _make_row(info, "Author", APP_AUTHOR)
        # (1) GitHub：超連結，指向個人頁面
        _make_row(info, "GitHub", APP_HANDLE,
                  link_url=APP_GITHUB_PROFILE)
        # (2) Email：超連結，點擊開啟寄信
        _make_row(info, "Email", APP_EMAIL,
                  link_command=self._contact_author)
        # License
        _make_row(info, "License", "MIT")

        tk.Frame(info, bg="#e0e0e0", height=1).pack(fill=tk.X, pady=10)

        # 連結按鈕區
        links = [
            (self._("about_github"),   APP_GITHUB),
            (self._("about_releases"), APP_RELEASES),
            ("GitHub Sponsors",        APP_SPONSORS),
            (self._("about_sponsor"),  APP_BMC),
        ]
        for lbl, url in links:
            u = url
            tk.Button(info, text=lbl, relief=tk.FLAT, bg="#e8f0fe", fg="#1a5fa8",
                      cursor="hand2", anchor="w", padx=6,
                      command=lambda u=u: webbrowser.open(u)).pack(fill=tk.X, pady=2)

        tk.Frame(info, bg="#e0e0e0", height=1).pack(fill=tk.X, pady=8)

        btn_row = tk.Frame(info, bg="white")
        btn_row.pack(fill=tk.X)
        tk.Button(btn_row, text=self._("about_report_bug"), command=self._report_bug,
                  bg="#cc2200", fg="white", relief=tk.FLAT, padx=8).pack(side=tk.LEFT)
        tk.Button(btn_row, text=self._("about_contact"), command=self._contact_author,
                  bg="#1a5fa8", fg="white", relief=tk.FLAT, padx=8).pack(side=tk.LEFT, padx=6)
        tk.Button(btn_row, text="OK", command=win.destroy,
                  bg="#888", fg="white", relief=tk.FLAT, padx=12).pack(side=tk.RIGHT)

    @staticmethod
    def _get_cpu_name() -> str:
        """Best-effort CPU model name for bug reports."""
        if os.name == "nt":
            try:
                result = subprocess.run(
                    [
                        "powershell", "-NoProfile", "-NonInteractive", "-Command",
                        "(Get-CimInstance Win32_Processor | Select-Object -First 1 -ExpandProperty Name)"
                    ],
                    capture_output=True, text=True, timeout=2, shell=False,
                )
                cpu = result.stdout.strip()
                if cpu:
                    return cpu
            except Exception:
                pass
            cpu = os.environ.get("PROCESSOR_IDENTIFIER", "").strip()
            if cpu:
                return cpu
        return (platform.processor() or "unknown").strip() or "unknown"

    @staticmethod
    def _format_system_info() -> str:
        """Return human-readable OS/Python details for bug reports."""
        py_bits = "64-bit" if sys.maxsize > 2**32 else "32-bit"
        os_name = platform.system() or sys.platform
        os_release = platform.release()
        os_version = platform.version()
        arch = platform.machine() or "unknown"
        cpu_name = FREDApp._get_cpu_name()
        return (
            f"OS: {os_name} {os_release} ({os_version})\n"
            f"CPU: {cpu_name}\n"
            f"Architecture: {arch}\n"
            f"Python: {platform.python_version()} {py_bits}"
        )

    # ── Bug 回報（(3) 直接貼入 log 內容；(4) 多語言草稿）────────────────────
    def _report_bug(self):
        """儲存並把完整 log 內容嵌入郵件 body，依語言產生對應草稿。"""
        # Record that the user started a bug report, then update the session log file.
        log_path = str(self._ensure_session_log_path() or "(not saved)")
        self._log_event("report_bug_selected", path=log_path)
        self._save_log()

        # 讀取目前 log 視窗的完整文字
        log_content = self._log.get("1.0", tk.END).strip()

        subject = self._("bug_subject")
        intro   = self._("bug_body_intro")
        log_hdr = self._("bug_body_log_header")

        log_path = str(self._current_log_path) if self._current_log_path else "(not saved)"
        system_info = self._format_system_info()

        # 組合 body：使用者描述區 + log 路徑 + 分隔線 + 完整 log
        raw_body = (
            f"FRED v{APP_VERSION}\n"
            f"{system_info}\n\n"
            + intro
            + self._("bug_body_log_path", path=log_path)
            + "\n"
            + log_hdr
            + log_content
        )

        # mailto: 的 body 有長度限制（約 2000 字元），截斷超長 log
        MAX_BODY = 1800
        if len(raw_body) > MAX_BODY:
            raw_body = raw_body[:MAX_BODY] + "\n...(log truncated, see saved file)"

        enc_subject = urllib.parse.quote(subject)
        enc_body    = urllib.parse.quote(raw_body)
        webbrowser.open(f"mailto:{APP_EMAIL}?subject={enc_subject}&body={enc_body}")

    # ── 聯絡作者（不帶入預設文字）────────────────────────────────────────────
    def _contact_author(self):
        webbrowser.open(f"mailto:{APP_EMAIL}")

    # ── 自動更新檢查 ──────────────────────────────────────────────────────────
    def _check_update_bg(self):
        """背景執行緒：從 GitHub 取得 VERSION.json 並在 UI queue 中回報。"""
        try:
            req = urllib.request.Request(
                VERSION_JSON_URL,
                headers={"User-Agent": f"FRED/{APP_VERSION}"},
            )
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = json.loads(resp.read().decode())
            latest = data.get("version", "")
            if latest and latest != APP_VERSION:
                self._ui_queue.put(("update_available", latest))
        except Exception:
            pass   # 找不到就靜默（預設最新版）

    def _show_update_dialog(self, latest_ver: str):
        """在 UI 執行緒顯示更新提示。若使用者已略過此版本則不顯示。"""
        settings = load_settings()
        skipped  = settings.get("skipped_version", "")
        if skipped == latest_ver:
            return   # 此版本已被略過

        win = tk.Toplevel(self.root)
        win.title(self._("update_title"))
        win.geometry("420x200")
        win.resizable(False, False)
        win.transient(self.root)
        win.grab_set()

        tk.Label(win, text=self._("update_available", ver=latest_ver, cur=APP_VERSION),
                 justify="left", padx=20, pady=20, font=("", 10)).pack(fill=tk.X)

        btn_row = tk.Frame(win, pady=12, padx=16)
        btn_row.pack(fill=tk.X, side=tk.BOTTOM)

        def go_download():
            webbrowser.open(APP_RELEASES)
            win.destroy()

        def skip_version():
            settings["skipped_version"] = latest_ver
            save_settings(settings)
            win.destroy()

        tk.Button(btn_row, text=self._("update_go"), command=go_download,
                  bg="#1a5fa8", fg="white", relief=tk.FLAT,
                  padx=12, font=("", 9, "bold")).pack(side=tk.LEFT)
        tk.Button(btn_row, text=self._("update_skip"), command=skip_version,
                  bg="#888", fg="white", relief=tk.FLAT, padx=10).pack(side=tk.LEFT, padx=6)
        tk.Button(btn_row, text=self._("update_later"), command=win.destroy,
                  bg="#aaa", fg="white", relief=tk.FLAT, padx=10).pack(side=tk.RIGHT)

    # ── 輔助 ──────────────────────────────────────────────────────────────────
    def _apply_btn_state(self, btn: tk.Button, enabled: bool):
        """(1) 統一管理按鈕啟用/停用的外觀：
           啟用 → 原色背景 + 白色文字
           停用 → 淡化背景 + 黑色文字
        """
        active_bg, dim_bg = self._btn_colors.get(btn, ("#888", "#ccc"))
        if enabled:
            btn.config(state=tk.NORMAL, bg=active_bg, fg="white", cursor="hand2")
        else:
            btn.config(state=tk.DISABLED, bg=dim_bg, fg="#333333", cursor="")

    def _autosave(self):
        """任何設定變數改變時靜默儲存（debounce 不必要，設定變更頻率低）。"""
        try:
            self._save_settings(silent=True)
        except Exception:
            pass

    def _on_close(self):
        """關閉視窗前儲存 geometry 並更新本次 session log。"""
        try:
            self._log_event("app_closing")
        except Exception:
            pass
        self._save_layout_settings()
        try:
            geo = self.root.geometry()
            d   = load_settings()
            d["window_geometry"] = geo
            save_settings(d)
        except Exception:
            pass
        self._write_current_log_file()
        self.root.destroy()

    def _shorten_status(self, msg: str) -> str:
        """Shorten status text so it never hides the action buttons."""
        try:
            width_px = max(300, self.root.winfo_width() - 560)
            max_chars = max(40, min(180, width_px // 7))
        except Exception:
            max_chars = 120
        if len(msg) <= max_chars:
            return msg
        return msg[:max_chars - 3] + "..."

    def _status(self, msg: str):
        self._status_full = msg
        self._status_var.set(self._shorten_status(msg))

    def _insert_log_line(self, ts: str, msg: str) -> None:
        line = f"[{ts}] {msg}"
        self._log.configure(state=tk.NORMAL)
        self._log.insert(tk.END, line + "\n")
        self._log.see(tk.END)
        self._log.configure(state=tk.DISABLED)
        # Every logged action is persisted immediately to the one session log file.
        self._write_current_log_file()

    def _render_log_record(self, rec: dict) -> str:
        if rec.get("kind") == "event":
            key = rec.get("key", "")
            kwargs = rec.get("kwargs", {})
            if key == "preview_report":
                return self._build_preview_report_from_paths(
                    list(kwargs.get("paths", [])),
                    kwargs.get("mode", "recycle"),
                    kwargs.get("scan_root", ""),
                    root_paths=list(kwargs.get("root_paths", [])) or None,
                )
            return self._(key, **kwargs)
        return rec.get("msg", "")

    def _rerender_log_records(self) -> None:
        if not getattr(self, "_log_records", None):
            return
        self._log.configure(state=tk.NORMAL)
        self._log.delete("1.0", tk.END)
        for rec in self._log_records:
            self._log.insert(tk.END, f"[{rec.get('ts', '')}] {self._render_log_record(rec)}\n")
        self._log.see(tk.END)
        self._log.configure(state=tk.DISABLED)
        self._write_current_log_file()

    def _log_event(self, key: str, **kwargs) -> None:
        ts = datetime.datetime.now().strftime("%H:%M:%S")
        rec = {"ts": ts, "kind": "event", "key": key, "kwargs": kwargs}
        self._log_records.append(rec)
        self._insert_log_line(ts, self._render_log_record(rec))

    def _log_append(self, msg: str):
        # (3) 加上時間戳
        ts  = datetime.datetime.now().strftime("%H:%M:%S")
        self._log_records.append({"ts": ts, "kind": "raw", "msg": msg})
        self._insert_log_line(ts, msg)

    def _show_log_context_menu(self, event):
        try:
            self._log_ctx.tk_popup(event.x_root, event.y_root)
        finally:
            self._log_ctx.grab_release()

    def _copy_log_selection(self):
        try:
            text = self._log.get(tk.SEL_FIRST, tk.SEL_LAST)
        except tk.TclError:
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(text)

    def _select_all_log(self):
        self._log.tag_add(tk.SEL, "1.0", tk.END)
        self._log.mark_set(tk.INSERT, "1.0")
        self._log.see(tk.INSERT)
        return "break"

    def _update_last_log_line(self, new_msg: str):
        """把 Log 視窗的最後一行替換成新訊息（用於語言切換時更新掃描完成文字）。"""
        self._log.configure(state=tk.NORMAL)
        content = self._log.get("1.0", tk.END)
        lines = content.rstrip("\n").split("\n")
        if lines:
            # 找到最後一條掃描完成的訊息行（含時間戳）並替換
            ts = datetime.datetime.now().strftime("%H:%M:%S")
            lines[-1] = f"[{ts}] {new_msg}"
            self._log.delete("1.0", tk.END)
            self._log.insert("1.0", "\n".join(lines) + "\n")
            self._log.see(tk.END)
        self._log.configure(state=tk.DISABLED)

    def _log_clear(self):
        self._log_records.clear()
        self._log.configure(state=tk.NORMAL)
        self._log.delete("1.0", tk.END)
        self._log.configure(state=tk.DISABLED)


# ── 主程式入口 ────────────────────────────────────────────────────────────────
def main():
    root = _BaseTk()
    try:
        style = ttk.Style(root)
        for theme in ("vista", "xpnative", "clam"):
            if theme in style.theme_names(): style.theme_use(theme); break
    except Exception: pass
    if os.name == "nt":
        try: ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception: pass
    try:
        icon_path = _resource_path("assets", "icon.ico")
        if icon_path.exists():
            root.iconbitmap(default=str(icon_path))
    except Exception:
        pass
    FREDApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()
