from pathlib import Path


def test_parallel_deletion_code_removed():
    source = (Path(__file__).resolve().parent.parent / "FRED.py").read_text(encoding="utf-8")
    assert "ThreadPoolExecutor" not in source
    assert "multiprocessing" not in source
    assert "_is_ssd" not in source
    assert "delete_workers" not in source
    assert "_workers_var" not in source
