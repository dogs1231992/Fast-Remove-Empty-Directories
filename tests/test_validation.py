from __future__ import annotations

from conftest import load_fred_module


def settings(**kwargs):
    fred = load_fred_module()
    return fred, fred.ScanSettings(**kwargs)


def test_validation_accepts_empty_tree(tmp_path):
    fred, s = settings()
    (tmp_path / "a" / "b").mkdir(parents=True)
    assert fred.FREDApp._check_empty_recursive(tmp_path / "a", s) is True


def test_validation_detects_new_file_after_scan(tmp_path):
    fred, s = settings()
    d = tmp_path / "candidate"
    d.mkdir()
    (d / "new.txt").write_text("new", encoding="utf-8")
    assert fred.FREDApp._check_empty_recursive(d, s) is False


def test_validation_allows_ignored_file(tmp_path):
    fred, s = settings()
    d = tmp_path / "candidate"
    d.mkdir()
    (d / "foo.tmp").write_text("noise", encoding="utf-8")
    assert fred.FREDApp._check_empty_recursive(d, s) is True


def test_validation_blocks_zero_byte_when_disabled(tmp_path):
    fred, s = settings(treat_zero_as_empty=False)
    d = tmp_path / "candidate"
    d.mkdir()
    (d / "empty.bin").write_bytes(b"")
    assert fred.FREDApp._check_empty_recursive(d, s) is False


def test_validation_accepts_zero_byte_when_enabled(tmp_path):
    fred, s = settings(treat_zero_as_empty=True)
    d = tmp_path / "candidate"
    d.mkdir()
    (d / "empty.bin").write_bytes(b"")
    assert fred.FREDApp._check_empty_recursive(d, s) is True


def test_validation_blocks_protected_dir_created_after_scan(tmp_path):
    fred, s = settings()
    d = tmp_path / "candidate"
    (d / "$RECYCLE.BIN").mkdir(parents=True)
    assert fred.FREDApp._check_empty_recursive(d, s) is False


def test_validation_blocks_manual_protected_path(tmp_path):
    d = tmp_path / "candidate"
    d.mkdir()
    fred, s = settings(protected_paths={str(d.resolve())})
    assert fred.FREDApp._check_empty_recursive(d, s) is False


def test_validation_blocks_non_directory(tmp_path):
    fred, s = settings()
    f = tmp_path / "file.txt"
    f.write_text("data", encoding="utf-8")
    assert fred.FREDApp._check_empty_recursive(f, s) is False


def test_validation_blocks_symlink(tmp_path):
    fred, s = settings()
    target = tmp_path / "target"
    target.mkdir()
    link = tmp_path / "link"
    try:
        link.symlink_to(target, target_is_directory=True)
    except (OSError, NotImplementedError):
        return
    assert fred.FREDApp._check_empty_recursive(link, s) is False


def test_locales_loaded_from_json():
    fred = load_fred_module()
    assert "en-US" in fred.LANG_ORDER
    assert fred.T("scan_btn", "en-US")
    assert fred.T("scan_btn", "zh-TW")
