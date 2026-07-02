from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_build_script_outputs_to_release_and_cleans_intermediates():
    script = (ROOT / "build_exe.bat").read_text(encoding="utf-8")

    assert 'set "RELEASE_DIR=release"' in script
    assert 'set "EXE_TARGET=%RELEASE_DIR%\\%APP_NAME%.exe"' in script
    assert 'move /y "%EXE_SOURCE%" "%EXE_TARGET%"' in script
    assert 'Get-FileHash $p -Algorithm SHA256' in script
    assert 'Get-FileHash $p -Algorithm SHA512' in script
    assert '%RELEASE_DIR%\\CHECKSUMS.txt' in script
    assert 'rmdir /s /q "%BUILD_DIR%"' in script
    assert 'rmdir /s /q "%DIST_DIR%"' in script


def test_build_outputs_are_gitignored():
    gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8")

    assert "build/" in gitignore
    assert "dist/" in gitignore
    assert "release/" in gitignore
    assert "__pycache__/" in gitignore
    assert ".pytest_cache/" in gitignore
