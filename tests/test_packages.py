import hashlib
import importlib.util
from pathlib import Path

import pytest
import yaml

spec = importlib.util.spec_from_file_location("packages", Path(__file__).parent.parent / "tools" / "packages.py")
packages = importlib.util.module_from_spec(spec)
spec.loader.exec_module(packages)


@pytest.fixture
def root(tmp_path):
    (tmp_path / "src" / "shell_hub").mkdir(parents=True)
    (tmp_path / "src" / "shell_hub" / "__init__.py").write_text('__version__ = "0.4.0"\n', encoding="utf-8")
    (tmp_path / "CHANGELOG.md").write_text(
        "# Changelog\n\n## 0.4.0 (2027-01-02)\n\n- `hub update`\n- arrows\n\n## 0.3.3 (2026-12-26)\n\n- old\n",
        encoding="utf-8")
    return tmp_path


def test_notes_are_those_of_the_version(root):
    assert packages.notes(root) == "- `hub update`\n- arrows\n"


def test_the_oldest_entry_ends_with_the_file(root):
    (root / "src" / "shell_hub" / "__init__.py").write_text('__version__ = "0.3.3"\n', encoding="utf-8")
    assert packages.notes(root) == "- old\n"


def test_a_version_without_notes_is_refused(root):
    (root / "src" / "shell_hub" / "__init__.py").write_text('__version__ = "0.4"\n', encoding="utf-8")
    with pytest.raises(SystemExit):
        packages.notes(root)


def test_the_scoop_manifest_names_the_zip_of_the_release(root):
    zipped = root / "hub-windows-x64.zip"
    zipped.write_bytes(b"zip")
    manifest = packages.scoop(zipped, root=root)
    assert manifest["url"].endswith("/releases/download/v0.4.0/hub-windows-x64.zip")
    assert manifest["hash"] == hashlib.sha256(b"zip").hexdigest() and manifest["version"] == "0.4.0"


def test_the_winget_files_name_the_zip_of_the_release(root):
    zipped = root / "hub-windows-x64.zip"
    zipped.write_bytes(b"zip")
    files = {name: yaml.safe_load(text) for name, text in packages.winget(zipped, root=root).items()}
    assert sorted(files) == ["RoJLD.ShellHub.installer.yaml", "RoJLD.ShellHub.locale.en-US.yaml", "RoJLD.ShellHub.yaml"]
    assert {(f["PackageIdentifier"], f["PackageVersion"]) for f in files.values()} == {("RoJLD.ShellHub", "0.4.0")}
    held = files["RoJLD.ShellHub.installer.yaml"]
    assert held["Installers"][0]["InstallerUrl"].endswith("/releases/download/v0.4.0/hub-windows-x64.zip")
    assert held["Installers"][0]["InstallerSha256"] == hashlib.sha256(b"zip").hexdigest().upper()
    assert held["NestedInstallerFiles"][0]["RelativeFilePath"] == "hub\\hub.exe"
    assert files["RoJLD.ShellHub.locale.en-US.yaml"]["License"] == "MIT"


def test_this_repository_can_be_released():
    assert packages.notes().strip()
