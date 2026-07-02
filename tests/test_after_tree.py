from __future__ import annotations

import threading
from pathlib import Path

from conftest import load_fred_module


def scan_root(root: Path, **kwargs):
    fred = load_fred_module()
    settings = fred.ScanSettings(**kwargs)
    scanner = fred.Scanner(root, settings, threading.Event())
    return fred, scanner.run()


def test_after_tree_keeps_nonempty_selected_root_even_without_child_folders(tmp_path):
    (tmp_path / "real.txt").write_text("data", encoding="utf-8")
    fred, root_node = scan_root(tmp_path)
    after = fred.build_after_tree(root_node)
    assert after is not None
    assert after.is_root
    assert after.is_scan_root
    assert after.path == tmp_path
    assert after.children == []


def test_after_tree_keeps_selected_root_when_empty_child_branch_is_removed(tmp_path):
    (tmp_path / "child" / "leaf").mkdir(parents=True)
    fred, root_node = scan_root(tmp_path)
    assert [c.path.name for c in fred.collect_candidates(root_node)] == ["child"]
    after = fred.build_after_tree(root_node)
    assert after is not None
    assert after.is_root
    assert after.is_scan_root
    assert after.path == tmp_path
    assert after.children == []


def test_after_tree_is_none_when_selected_root_itself_is_deleted(tmp_path):
    fred, root_node = scan_root(tmp_path, delete_empty_roots=True)
    assert [c.path for c in fred.collect_candidates(root_node)] == [tmp_path]
    assert fred.build_after_tree(root_node) is None
