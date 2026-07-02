from pathlib import Path

SOURCE = (Path(__file__).resolve().parent.parent / "FRED.py").read_text(encoding="utf-8")


def test_full_tree_toggle_and_expand_collapse_controls_exist():
    assert "self._show_full_tree_var = tk.BooleanVar(value=False)" in SOURCE
    assert "command=self._on_toggle_full_tree" in SOURCE
    assert "command=self._expand_all_trees" in SOURCE
    assert "command=self._collapse_all_trees" in SOURCE
    assert "self._opt_bar_lbl" not in SOURCE


def test_tree_redraw_defaults_to_expanded_unless_user_collapses():
    assert "self._trees_collapsed_manually = False" in SOURCE
    assert "open_state = not self._trees_collapsed_manually" in SOURCE
    assert "def _tree_item_default_open" in SOURCE
    assert "def _expand_branches_for_paths" in SOURCE
    assert "self._apply_protection_change(expand_paths=norms)" in SOURCE


def test_collapse_all_keeps_only_display_root_open():
    assert "def _is_display_root_node" in SOURCE
    assert "return bool(node and node.is_root)" in SOURCE
    assert "node.is_root or node.is_scan_root" not in SOURCE
    assert "show exactly one level below the root" in SOURCE
    assert "keep_roots_open=True" in SOURCE
    assert "self._tree_item_default_open(node)" in SOURCE


def test_manual_protection_listbox_has_scrollbar_and_multiselect():
    assert "self._prot_scrollbar = ttk.Scrollbar" in SOURCE
    assert "selectmode=tk.EXTENDED" in SOURCE
    assert "yscrollcommand=self._prot_scrollbar.set" in SOURCE
    assert "self._prot_scrollbar.config(command=self._prot_listbox.yview)" in SOURCE


def test_context_menu_uses_effective_protection_state_for_multiselect():
    assert "protected_flags = [bool(n.protected or n.user_protected) for n in editable]" in SOURCE


def test_bug_report_uses_real_platform_info_and_log_path_before_inline_log():
    assert "import ctypes, fnmatch, json, os, platform, queue, shutil, subprocess, sys, time" in SOURCE
    assert "def _format_system_info" in SOURCE
    assert "def _get_cpu_name" in SOURCE
    assert "CPU: {cpu_name}" in SOURCE
    assert "Architecture: {arch}" in SOURCE
    assert "f\"OS: {sys.platform}\\n\\n\"" not in SOURCE
    assert "bug_body_log_path" in SOURCE
    body_start = SOURCE.index('raw_body = (')
    assert SOURCE.index('bug_body_log_path', body_start) < SOURCE.index('log_hdr', body_start)


def test_layout_ratios_are_restored_and_saved():
    assert "def _restore_layout_settings" in SOURCE
    assert "def _save_layout_settings" in SOURCE
    assert "main_split_ratio" in SOURCE
    assert "tree_split_ratio" in SOURCE
    assert "log_split_ratio" in SOURCE
    assert "0.80" in SOURCE  # default: log panel is about 20% height
    assert 'self._tree_paned.bind("<ButtonRelease-1>"' in SOURCE
    assert 'self._v_paned.bind("<ButtonRelease-1>"' in SOURCE
    assert 'self._main_paned.bind("<ButtonRelease-1>"' in SOURCE


def test_status_text_is_truncated_so_buttons_remain_visible():
    assert "def _shorten_status" in SOURCE
    assert "self._status_label" in SOURCE
    assert "btn_row.pack(side=tk.RIGHT)" in SOURCE
    assert 'return msg[:max_chars - 3] + "..."' in SOURCE


def test_scan_error_ignore_option_is_removed_and_full_tree_default_is_off():
    assert "ignore_scan_errors" not in SOURCE
    assert "_err_var" not in SOURCE
    assert "opt_errors" not in SOURCE
    assert "self._show_full_tree_var.set(d.get(\"show_full_tree\", False))" in SOURCE


def test_log_context_menu_and_session_log_file_exist():
    assert "self._log_ctx = tk.Menu" in SOURCE
    assert "def _copy_log_selection" in SOURCE
    assert "def _select_all_log" in SOURCE
    assert "def _ensure_session_log_path" in SOURCE
    assert "def _write_current_log_file" in SOURCE
    assert "def _init_session_log" in SOURCE
    assert "self._current_log_path = LOG_DIR / f\"FRED_{ts}.log\"" in SOURCE
    assert "app_started" in SOURCE


def test_structured_log_rerenders_on_language_change():
    assert "self._log_records" in SOURCE
    assert "def _log_event" in SOURCE
    assert "def _rerender_log_records" in SOURCE
    assert "self._rerender_log_records()" in SOURCE


def test_settings_panel_is_scrollable_with_fixed_buttons():
    assert "self._settings_canvas = tk.Canvas" in SOURCE
    assert "self._settings_vsb = tk.Scrollbar" in SOURCE
    assert "self._settings_vsb.grid_remove()" in SOURCE
    assert "br.grid(row=1, column=0, sticky=\"ew\"" in SOURCE


def test_language_combobox_selection_is_cleared():
    assert "self._lang_combo.selection_clear()" in SOURCE
    assert "self.root.after(1, self.root.focus_set)" in SOURCE


def test_scan_does_not_clear_session_log():
    start_idx = SOURCE.index("def _start_scan")
    end_idx = SOURCE.index("def _cancel", start_idx)
    start_scan_source = SOURCE[start_idx:end_idx]
    assert "self._log_clear()" not in start_scan_source


def test_permanent_delete_warning_exists_before_actual_delete():
    assert "permanent_delete_warning_title" in SOURCE
    assert "permanent_delete_warning" in SOURCE
    assert "dsettings.mode == \"permanent\"" in SOURCE
    assert "messagebox.askyesno" in SOURCE


def test_bottom_action_bar_is_packed_before_main_pane_and_window_is_workarea_bounded():
    assert "before=self._main_paned" in SOURCE
    assert "def _screen_work_area" in SOURCE
    assert "SPI_GETWORKAREA" in SOURCE
    assert "self.root.maxsize(work_w, work_h)" in SOURCE
    assert "self.root.minsize(min_w, min_h)" in SOURCE


def test_settings_scrollbar_should_be_thicker():
    assert "width=24" in SOURCE


def test_default_height_uses_twenty_percent_multiplier_and_workarea_cap():
    assert "base_h = min(920, max(700, usable_h))" in SOURCE
    assert "default_h = min(usable_h, int(base_h * 1.20))" in SOURCE
    assert "self.root.geometry(f\"+{work_x}+{work_y}\")" in SOURCE
    assert "self.root.geometry(f\"{default_w}x{default_h}+{work_x}+{work_y}\")" in SOURCE


def test_reset_defaults_forces_window_back_to_workarea_origin():
    assert "def _schedule_default_window_geometry" in SOURCE
    assert 'self.root.state("normal")' in SOURCE
    assert "Move first, then resize" in SOURCE
    assert "self._schedule_default_window_geometry()" in SOURCE


def test_max_scan_depth_option_removed_and_settings_pruned():
    assert "max_depth" not in SOURCE.replace('data.pop("max_depth", None)', "")
    assert "_depth_var" not in SOURCE
    assert "_depth_spinbox" not in SOURCE
    assert "_depth_lbl" not in SOURCE
    assert "Max scan depth" not in SOURCE
    assert "depth >" not in SOURCE
    assert 'data.pop("max_depth", None)' in SOURCE
