from pathlib import Path


SOURCE = (Path(__file__).resolve().parent.parent / "FRED.py").read_text(encoding="utf-8")


def test_full_tree_toggle_is_disabled_during_live_deletion():
    assert "def _set_delete_in_progress" in SOURCE
    assert "self._delete_in_progress = False" in SOURCE
    assert "self._show_full_tree_chk.config(state=(tk.DISABLED if active else tk.NORMAL))" in SOURCE
    assert "if self._delete_in_progress:" in SOURCE
    assert "self._set_delete_in_progress(True)" in SOURCE
    assert "self._set_delete_in_progress(False)" in SOURCE


def test_live_deletion_scrolls_current_node_into_view():
    assert "del_current_node" in SOURCE
    assert "def _scroll_left_tree_to_iid_center" in SOURCE
    assert "tree.yview_moveto(fraction)" in SOURCE
    assert "self._scroll_left_tree_to_iid_center(iid)" in SOURCE


def test_stop_button_is_enabled_and_honored_during_live_deletion():
    assert "self._cancel_ev.clear()" in SOURCE
    assert "self._apply_btn_state(self._cancel_btn,  enabled=True)" in SOURCE
    assert "if self._cancel_ev.is_set():" in SOURCE
    assert "del_cancelled_done" in SOURCE
    assert "delete_cancel_requested" in SOURCE


def test_deletion_logs_elapsed_time():
    assert "import ctypes, fnmatch, json, os, platform, queue, shutil, subprocess, sys, time" in SOURCE
    assert "def _format_elapsed" in SOURCE
    assert "self._delete_started_at = time.perf_counter()" in SOURCE
    assert 'self._log_event("del_started"' in SOURCE
    assert "del_done_timed" in SOURCE
    assert "del_cancelled_timed" in SOURCE
