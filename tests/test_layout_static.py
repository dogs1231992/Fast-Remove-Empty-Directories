from pathlib import Path


def test_equalize_panels_compatibility_wrapper_exists():
    source = (Path(__file__).resolve().parent.parent / "FRED.py").read_text(encoding="utf-8")
    assert "def _equalize_panels" in source
    assert "self._restore_layout_settings()" in source


def test_reset_defaults_uses_same_computed_default_window_geometry():
    source = (Path(__file__).resolve().parent.parent / "FRED.py").read_text(encoding="utf-8")
    assert "def _default_window_metrics" in source
    assert "def _apply_default_window_geometry" in source
    assert 'self.root.geometry("1400x780")' not in source
    assert "self._apply_default_window_geometry()" in source


def test_reset_defaults_rescans_current_roots_after_settings_change():
    source = (Path(__file__).resolve().parent.parent / "FRED.py").read_text(encoding="utf-8")
    assert "def _schedule_rescan_after_reset" in source
    reset_idx = source.index("def _reset_settings")
    reset_source = source[reset_idx:source.index("# ── 保護路徑", reset_idx)]
    assert "self._zero_var.set(False)" in reset_source
    assert "self._delete_empty_roots_var.set(False)" in reset_source
    assert "self._user_protected_paths.clear()" in reset_source
    assert "self._user_unprotected_paths.clear()" in reset_source
    assert "self._save_settings(silent=True)" in reset_source
    assert "self._schedule_rescan_after_reset()" in reset_source
    assert reset_source.index("self._save_settings(silent=True)") < reset_source.index("self._schedule_rescan_after_reset()")
    assert "self._start_scan()" in source[source.index("def _schedule_rescan_after_reset"):source.index("def _reset_settings")]


def test_first_run_without_saved_geometry_uses_same_delayed_default_geometry_as_reset():
    source = (Path(__file__).resolve().parent.parent / "FRED.py").read_text(encoding="utf-8")
    load_idx = source.index("def _load_settings")
    load_source = source[load_idx:source.index("def _save_settings", load_idx)]
    assert "geo = d.get(\"window_geometry\", \"\")" in load_source
    assert "else:" in load_source
    assert "self._schedule_default_window_geometry()" in load_source
