from __future__ import annotations

from conftest import load_fred_module


def preview_app(lang: str = "en-US"):
    fred = load_fred_module()
    app = fred.FREDApp.__new__(fred.FREDApp)
    app._lang = lang
    return fred, app


def after_section(report: str) -> str:
    return report.split("[ Paths preserved after deletion ]", 1)[1]


def test_preview_report_does_not_preserve_deleted_root(tmp_path):
    fred, app = preview_app("en-US")
    root = str(tmp_path / "selected_root")
    report = app._build_preview_report_from_paths(
        [root],
        "recycle",
        root,
        root_paths=[root],
    )
    section = after_section(report)
    assert "Nothing remains after deletion." in section
    assert "Root (never deleted)" not in report
    assert "Preserved root" not in section


def test_preview_report_preserves_root_when_only_child_is_deleted(tmp_path):
    fred, app = preview_app("en-US")
    root = str(tmp_path / "selected_root")
    child = str(tmp_path / "selected_root" / "empty_child")
    report = app._build_preview_report_from_paths(
        [child],
        "recycle",
        root,
        root_paths=[root],
    )
    section = after_section(report)
    assert f"Preserved root: {root}" in section
    assert "Nothing remains after deletion." not in section


def test_preview_report_handles_mixed_multi_root_preservation(tmp_path):
    fred, app = preview_app("en-US")
    root_deleted = str(tmp_path / "deleted_root")
    root_kept = str(tmp_path / "kept_root")
    report = app._build_preview_report_from_paths(
        [root_deleted],
        "recycle",
        f"{root_deleted}; {root_kept}",
        root_paths=[root_deleted, root_kept],
    )
    section = after_section(report)
    assert f"Preserved root: {root_kept}" in section
    assert f"Preserved root: {root_deleted}" not in section
