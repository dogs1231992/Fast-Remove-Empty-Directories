from pathlib import Path

SOURCE = (Path(__file__).resolve().parent.parent / "FRED.py").read_text(encoding="utf-8")


def test_save_button_rescans_after_saving_settings():
    assert "command=lambda: self._save_settings(silent=False, rescan=True)" in SOURCE
    assert "def _save_settings(self, silent: bool = False, rescan: bool = False)" in SOURCE
    assert "if rescan:" in SOURCE
    assert "self._update_config_rule_signatures()" in SOURCE
    assert "self._schedule_rescan_with_current_settings(delay=80)" in SOURCE


def test_enter_in_rule_text_boxes_saves_and_rescans_once():
    assert 'self._ignore_txt.bind("<Return>", self._on_config_text_return)' in SOURCE
    assert 'self._protect_txt.bind("<Return>", self._on_config_text_return)' in SOURCE
    assert "def _on_config_text_return" in SOURCE
    assert "def _schedule_save_and_rescan_from_config_text" in SOURCE
    assert "self._save_settings(silent=True)" in SOURCE
    assert "self._update_config_rule_signatures()" in SOURCE
    assert "self._schedule_rescan_with_current_settings(delay=30)" in SOURCE
    assert "self._settings_rescan_job" in SOURCE


def test_text_typing_autosaves_but_does_not_rescan_on_every_keyrelease():
    assert "def _on_config_text_keyrelease" in SOURCE
    assert "lambda e: self._on_config_text_keyrelease(e, self._ignore_txt, \"ignore\")" in SOURCE
    assert "lambda e: self._on_config_text_keyrelease(e, self._protect_txt, \"protect\")" in SOURCE
    assert "self._autosave()" in SOURCE
    assert "keysym not in {\"BackSpace\", \"Delete\"}" in SOURCE
    keyrelease_lines = [line for line in SOURCE.splitlines() if '<KeyRelease>' in line]
    assert all('_start_scan' not in line for line in keyrelease_lines)
    assert all('_schedule_rescan_with_current_settings' not in line for line in keyrelease_lines)


def test_deleting_effective_rule_lines_saves_and_rescans():
    assert "def _rules_signature" in SOURCE
    assert "def _update_config_rule_signatures" in SOURCE
    assert "len(new_sig) != len(old_sig)" in SOURCE
    assert "self._schedule_save_and_rescan_from_config_text()" in SOURCE


def test_scan_affecting_checkboxes_save_and_rescan():
    assert "def _on_scan_affecting_option_change" in SOURCE
    assert "command=self._on_scan_affecting_option_change" in SOURCE
    assert "self._schedule_rescan_with_current_settings(delay=100)" in SOURCE
    for var in ["self._zero_var", "self._hidden_var", "self._system_var", "self._delete_empty_roots_var"]:
        assert var in SOURCE


def test_scan_error_notifications_are_always_detailed_log_only():
    assert 'elif kind == "scan_err_notify"' in SOURCE
    block = SOURCE[SOURCE.index('elif kind == "scan_err_notify"'):SOURCE.index('elif kind == "del_current_node"')]
    assert 'self._log_event("scan_error_log", message=payload)' in block
    assert 'messagebox.showwarning' not in block
    assert 'ignore_scan_errors' not in SOURCE
    assert '_err_var' not in SOURCE
