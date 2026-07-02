from __future__ import annotations

import threading

from conftest import load_fred_module


def scan(root, **kwargs):
    fred = load_fred_module()
    settings = fred.ScanSettings(**kwargs)
    scanner = fred.Scanner(root, settings, threading.Event())
    root_node = scanner.run()
    return fred, root_node, scanner.candidates


def names(candidates):
    return sorted(c.path.name for c in candidates)


def test_top_level_empty_tree_returns_highest_candidate(tmp_path):
    (tmp_path / "a" / "b" / "c").mkdir(parents=True)
    _, _, candidates = scan(tmp_path)
    assert names(candidates) == ["a"]


def test_real_file_blocks_candidate(tmp_path):
    d = tmp_path / "keep"
    d.mkdir()
    (d / "real.txt").write_text("data", encoding="utf-8")
    _, _, candidates = scan(tmp_path)
    assert candidates == []


def test_ignored_tmp_file_is_empty(tmp_path):
    d = tmp_path / "cache"
    d.mkdir()
    (d / "foo.tmp").write_text("noise", encoding="utf-8")
    _, _, candidates = scan(tmp_path)
    assert names(candidates) == ["cache"]


def test_zero_byte_file_default_blocks_candidate(tmp_path):
    d = tmp_path / "zero"
    d.mkdir()
    (d / "empty.bin").write_bytes(b"")
    _, _, candidates = scan(tmp_path)
    assert candidates == []


def test_zero_byte_file_can_be_treated_as_empty_when_enabled(tmp_path):
    d = tmp_path / "zero"
    d.mkdir()
    (d / "empty.bin").write_bytes(b"")
    _, _, candidates = scan(tmp_path, treat_zero_as_empty=True)
    assert names(candidates) == ["zero"]


def test_protected_dir_name_blocks_candidate(tmp_path):
    d = tmp_path / "parent"
    (d / "$RECYCLE.BIN").mkdir(parents=True)
    _, _, candidates = scan(tmp_path)
    assert candidates == []


def test_root_is_never_candidate(tmp_path):
    fred, root_node, candidates = scan(tmp_path)
    assert root_node.is_root
    assert root_node not in candidates
    assert candidates == []


def test_manual_protected_path_blocks_candidate(tmp_path):
    d = tmp_path / "safe"
    d.mkdir()
    _, _, candidates = scan(tmp_path, protected_paths={str(d.resolve())})
    assert candidates == []


def test_nested_empty_with_nonempty_sibling_returns_only_empty_branch(tmp_path):
    (tmp_path / "empty" / "a" / "b").mkdir(parents=True)
    keep = tmp_path / "keep"
    keep.mkdir()
    (keep / "real.txt").write_text("data", encoding="utf-8")
    _, _, candidates = scan(tmp_path)
    assert names(candidates) == ["empty"]


def test_ignore_pattern_case_insensitive(tmp_path):
    d = tmp_path / "case"
    d.mkdir()
    (d / "Thumbs.DB").write_text("noise", encoding="utf-8")
    _, _, candidates = scan(tmp_path)
    assert names(candidates) == ["case"]


def test_root_can_be_candidate_when_enabled(tmp_path):
    fred, root_node, candidates = scan(tmp_path, delete_empty_roots=True)
    assert root_node.is_root
    assert root_node.can_delete
    assert [c.path for c in candidates] == [tmp_path]


def test_root_still_not_candidate_by_default(tmp_path):
    fred, root_node, candidates = scan(tmp_path)
    assert root_node.is_root
    assert not root_node.can_delete
    assert candidates == []


def test_multiple_scan_roots_keep_roots_but_find_empty_branches(tmp_path):
    fred = load_fred_module()
    root_a = tmp_path / "root_a"
    root_b = tmp_path / "root_b"
    root_a.mkdir()
    (root_b / "empty_branch" / "leaf").mkdir(parents=True)
    settings = fred.ScanSettings()
    virtual = fred.DirNode(path=tmp_path / "selected", depth=0, is_root=True)
    for p in [root_a, root_b]:
        scanner = fred.Scanner(p, settings, threading.Event())
        virtual.children.append(scanner.run(as_child_root=True))
    fred._reset_candidates(virtual)
    fred._find_candidates_inplace(virtual)
    assert sorted(c.path.name for c in fred.collect_candidates(virtual)) == ["empty_branch"]


def test_multiple_scan_roots_can_delete_empty_selected_roots_when_enabled(tmp_path):
    fred = load_fred_module()
    root_a = tmp_path / "root_a"
    root_b = tmp_path / "root_b"
    root_a.mkdir()
    (root_b / "leaf").mkdir(parents=True)
    settings = fred.ScanSettings(delete_empty_roots=True)
    virtual = fred.DirNode(path=tmp_path / "selected", depth=0, is_root=True)
    for p in [root_a, root_b]:
        scanner = fred.Scanner(p, settings, threading.Event())
        virtual.children.append(scanner.run(as_child_root=True))
    fred._reset_candidates(virtual)
    fred._find_candidates_inplace(virtual)
    assert sorted(c.path.name for c in fred.collect_candidates(virtual)) == ["root_a", "root_b"]


def test_cancelled_scan_does_not_emit_per_parent_errors(tmp_path):
    fred = load_fred_module()
    deep = tmp_path / "a" / "b" / "c"
    deep.mkdir(parents=True)
    errors = []
    cancel = threading.Event()

    def on_progress(_path):
        cancel.set()

    scanner = fred.Scanner(
        tmp_path, fred.ScanSettings(), cancel,
        on_progress=on_progress, on_error=errors.append,
    )
    try:
        scanner.run()
    except InterruptedError:
        pass
    assert errors == []
    assert scanner.total_errors == 0


def test_scan_errors_are_logged_and_never_deletable(tmp_path, monkeypatch):
    fred = load_fred_module()
    bad = tmp_path / "unreadable"
    bad.mkdir()
    errors = []
    original_scandir = fred.os.scandir

    def fake_scandir(path):
        if fred.Path(path) == bad:
            raise PermissionError("blocked for test")
        return original_scandir(path)

    monkeypatch.setattr(fred.os, "scandir", fake_scandir)
    scanner = fred.Scanner(tmp_path, fred.ScanSettings(), threading.Event(), on_error=errors.append)
    root = scanner.run()

    assert scanner.total_errors == 1
    assert errors and str(bad) in errors[0]
    assert root.is_empty is False
    assert root.can_delete is False
    assert scanner.candidates == []


def test_scanner_always_descends_to_leaf_candidates(tmp_path):
    # Earlier versions had an optional max-depth cutoff that marked deeper
    # folders as skipped. The current release always scans to the leaves so
    # the highest truly empty branch is still found.
    (tmp_path / "a" / "b" / "c" / "d").mkdir(parents=True)
    _, _, candidates = scan(tmp_path)
    assert names(candidates) == ["a"]
