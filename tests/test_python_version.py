from __future__ import annotations

from pathlib import Path

import pytest

from nucleant.python.cpython_android import ANDROID_VERSION
from nucleant.python.python_apple import DEFAULT_APPLE_PY_VERSION
from nucleant.python.python_version import (
    SupportedPythonVersion,
    UnsupportedPythonVersionError,
    read_python_version_pin,
)

# The default release of each platform, for a project that names no exact one.
DEFAULTS = (ANDROID_VERSION, DEFAULT_APPLE_PY_VERSION)


def _pin(project: Path, text: str | None):
    project.mkdir(parents=True, exist_ok=True)
    if text is not None:
        (project / ".python-version").write_text(text)
    return read_python_version_pin(project)


def test_no_file_is_the_default(tmp_path: Path):
    pin = _pin(tmp_path, None)
    assert pin.major_minor_or("3.13") == "3.13"
    assert [pin.resolve(default) for default in DEFAULTS] == list(DEFAULTS)


def test_major_minor_of_the_default_is_each_platforms_default(tmp_path: Path):
    pin = _pin(tmp_path, "3.13\n")
    assert pin.major_minor_or("3.13") == "3.13"
    assert [pin.resolve(default) for default in DEFAULTS] == list(DEFAULTS)
    # uv gets the version as written, not a release nucleant picked.
    assert pin.full_or("3.13") == "3.13"


def test_another_major_minor_is_its_newest_release(tmp_path: Path):
    pin = _pin(tmp_path, "3.14\n")
    newest = SupportedPythonVersion.latest_for("3.14")
    assert newest is not None and newest.startswith("3.14.")
    assert pin.major_minor_or("3.13") == "3.14"
    assert [pin.resolve(default) for default in DEFAULTS] == [newest, newest]


@pytest.mark.parametrize(
    "text",
    ["3.13.11\n", "# the app's Python\n\n3.13.11\n", "cpython-3.13.11-macos-aarch64-none\n"],
)
def test_exact_release_is_that_release_everywhere(tmp_path: Path, text: str):
    pin = _pin(tmp_path, text)
    assert pin.major_minor_or("3.14") == "3.13"
    assert [pin.resolve(default) for default in DEFAULTS] == ["3.13.11", "3.13.11"]
    assert pin.full_or("3.13") == "3.13.11"


@pytest.mark.parametrize("text", ["3.12\n", "3.13.0\n", "pypy3.11\n"])
def test_version_without_a_build_is_an_error_listing_the_supported(tmp_path: Path, text: str):
    with pytest.raises(UnsupportedPythonVersionError) as error:
        _pin(tmp_path, text)
    for version in SupportedPythonVersion.values():
        assert version in str(error.value)
