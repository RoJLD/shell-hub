import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("release", Path(__file__).parent.parent / "tools" / "release.py")
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)


def _tree(tmp_path):
    (tmp_path / "changes").mkdir()
    (tmp_path / "changes" / "README.md").write_text("kept\n", encoding="utf-8")
    (tmp_path / "src" / "shell_hub").mkdir(parents=True)
    (tmp_path / "src" / "shell_hub" / "__init__.py").write_text('__version__ = "0.3.3"\n', encoding="utf-8")
    (tmp_path / "CHANGELOG.md").write_text("# Changelog\n\nIntro.\n\n## 0.3.3 (2026-12-26)\n\n- old\n", encoding="utf-8")
    return tmp_path


def test_release_gathers_notes_and_sets_the_version(tmp_path):
    root = _tree(tmp_path)
    (root / "changes" / "b-edit.md").write_text("- `hub edit`\n", encoding="utf-8")
    (root / "changes" / "a-picker.md").write_text("- arrows\n\n", encoding="utf-8")
    assert release.release("0.4.0", root, today="2027-01-02") == ["- arrows", "- `hub edit`"]
    log = (root / "CHANGELOG.md").read_text(encoding="utf-8")
    assert log.index("## 0.4.0 (2027-01-02)") < log.index("- arrows") < log.index("## 0.3.3")
    assert '"0.4.0"' in (root / "src" / "shell_hub" / "__init__.py").read_text(encoding="utf-8")
    assert [p.name for p in (root / "changes").iterdir()] == ["README.md"]


@pytest.mark.parametrize("version", ["0.3.3", "0.3", "next"])
def test_release_refuses_a_version_that_does_not_go_up(tmp_path, version):
    root = _tree(tmp_path)
    (root / "changes" / "a.md").write_text("- x\n", encoding="utf-8")
    with pytest.raises(SystemExit):
        release.release(version, root)


def test_release_refuses_without_notes(tmp_path):
    with pytest.raises(SystemExit):
        release.release("0.4.0", _tree(tmp_path))
