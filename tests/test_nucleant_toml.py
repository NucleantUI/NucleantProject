from __future__ import annotations

import tomllib
from pathlib import Path

import pytest

from nucleant import init_template
from nucleant.nucleant_toml import NucleantToml, NucleantTomlError


def test_init_template_is_valid_toml_and_loads(project: Path):
    config = NucleantToml.load(project)
    assert config.app_name == "MyApp"
    assert config.name == "myapp"
    assert config.bootstrap == "nucleantui"
    assert config.toolchain.swift == "6.3.3"
    assert config.toolchain.swiftly is True
    assert config.android is not None
    assert config.android.package_name == "org.example.myapp"
    assert [a.value for a in config.android.archs] == ["arm64-v8a"]
    assert config.android.min_api == 28
    assert config.apple is not None and config.apple.ios and config.apple.macos
    assert config.apple.ios.minimum_deployment == "17.0"
    assert config.has_linux and not config.has_wasm
    assert config.python_enabled is False


def test_template_lists_no_packages():
    """Packages are Package.swift's business, NucleantUI included."""
    text = init_template.nucleant_toml("A", "a", "A", "AApp")
    data = tomllib.loads(text)
    assert data["swift"] == {"target": "A", "entry": "AApp", "env": {}}
    assert "nucleantui" not in data
    assert "LOCAL_DEV" not in text


def test_missing_file_is_a_clear_error(tmp_path: Path):
    with pytest.raises(NucleantTomlError, match="nucleant init"):
        NucleantToml.load(tmp_path)


def test_bad_arch_is_rejected(tmp_path: Path):
    (tmp_path / "nucleant.toml").write_text('[android]\npackage_name = "a.b"\narchs = ["armeabi-v7a"]\n')
    with pytest.raises(NucleantTomlError, match="archs"):
        NucleantToml.load(tmp_path)


def test_tools_root(tmp_path: Path):
    from nucleant.nucleant_toml import AndroidData

    assert AndroidData({"package_name": "a.b"}).tools_root(tmp_path) == tmp_path / ".nucleant"
    assert AndroidData({"package_name": "a.b", "global_tools": True}).tools_root(tmp_path) == Path.home() / ".nucleant"
    custom = AndroidData({"package_name": "a.b", "global_tools": True, "global_tools_path": "~/x"})
    assert custom.tools_root(tmp_path) == Path.home() / "x"


def test_python_is_the_projects_choice(tmp_path: Path):
    """Off unless nucleant.toml turns it on; nothing else decides."""
    (tmp_path / "nucleant.toml").write_text('app_name = "A"\n')
    assert NucleantToml.load(tmp_path).python_enabled is False

    (tmp_path / "nucleant.toml").write_text('app_name = "A"\n[python]\nenabled = false\n')
    assert NucleantToml.load(tmp_path).python_enabled is False

    (tmp_path / "nucleant.toml").write_text('app_name = "A"\n[python]\nenabled = true\n')
    assert NucleantToml.load(tmp_path).python_enabled is True
