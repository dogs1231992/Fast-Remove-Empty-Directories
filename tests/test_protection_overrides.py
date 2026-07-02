from __future__ import annotations

import threading

from conftest import load_fred_module


def scan(root, **kwargs):
    fred = load_fred_module()
    settings = fred.ScanSettings(**kwargs)
    scanner = fred.Scanner(root, settings, threading.Event())
    root_node = scanner.run()
    return fred, root_node, scanner.candidates


def candidate_paths(candidates):
    return sorted(str(c.path) for c in candidates)


def test_unprotected_child_overrides_protected_parent_and_becomes_candidate(tmp_path):
    l2 = tmp_path / "Old" / "A" / "L1" / "L2"
    l4 = l2 / "L3" / "L4"
    l4.mkdir(parents=True)
    (l2 / "real.txt").write_text("data", encoding="utf-8")

    protected = {str((l2 / "L3").resolve())}
    unprotected = {str(l4.resolve())}

    _, _, candidates = scan(
        tmp_path,
        protected_paths=protected,
        unprotected_paths=unprotected,
    )

    assert candidate_paths(candidates) == [str(l4)]


def test_protected_parent_is_scanned_so_child_override_is_visible(tmp_path):
    parent = tmp_path / "parent"
    child = parent / "child"
    child.mkdir(parents=True)

    _, root_node, candidates = scan(
        tmp_path,
        protected_paths={str(parent.resolve())},
        unprotected_paths={str(child.resolve())},
    )

    parent_node = root_node.children[0]
    assert parent_node.path == parent
    assert parent_node.user_protected is True
    assert parent_node.children[0].path == child
    assert parent_node.children[0].user_protected is False
    assert candidate_paths(candidates) == [str(child)]
