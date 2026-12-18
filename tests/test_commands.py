from __future__ import annotations

import argparse
from pathlib import Path

import pytest

from nucleant.commands import apple
from nucleant.commands.apple import AppleCommands


def _macos_run(project: Path, monkeypatch: pytest.MonkeyPatch, *argv: str) -> list[tuple]:
    """Run ``nucleant apple macos run …`` in ``project`` with both ways of
    running stubbed out; what was called, and with what."""
    calls: list[tuple] = []

    class Xcode:
        def macos_run_app(self, variant: str = "debug", app_args: list[str] | None = None) -> int:
            calls.append(("xcode", variant, app_args))
            return 3

    def swift_run(self, host: str, configuration: str = "debug", app_args: list[str] | None = None) -> int:
        calls.append(("swift run", host, configuration, app_args))
        return 4

    monkeypatch.chdir(project)
    monkeypatch.setattr(apple, "XcodeProject", Xcode)
    monkeypatch.setattr(apple.DesktopProject, "run", swift_run)

    parser = argparse.ArgumentParser()
    AppleCommands().register(parser.add_subparsers(dest="group", required=True))
    args = parser.parse_args(["apple", "macos", "run", *argv])
    calls.append(("exit", args.func(args)))
    return calls


def _enable_python(project: Path) -> None:
    toml = project / "nucleant.toml"
    text = toml.read_text()
    assert "[python]\nenabled = false" in text
    toml.write_text(text.replace("[python]\nenabled = false", "[python]\nenabled = true"))


def test_macos_run_is_swift_run(project: Path, monkeypatch: pytest.MonkeyPatch):
    assert _macos_run(project, monkeypatch, "release", "--", "clip.mkv") == [
        ("swift run", "macos", "release", ["clip.mkv"]),
        ("exit", 4),
    ]


def test_macos_run_xcode_is_the_app(project: Path, monkeypatch: pytest.MonkeyPatch):
    assert _macos_run(project, monkeypatch, "--xcode", "debug", "--", "clip.mkv") == [
        ("xcode", "debug", ["clip.mkv"]),
        ("exit", 3),
    ]


def test_macos_run_with_python_is_the_app(project: Path, monkeypatch: pytest.MonkeyPatch):
    # `swift run` has no Python beside the executable; the .app does.
    _enable_python(project)
    assert _macos_run(project, monkeypatch, "release", "--", "clip.mkv") == [
        ("xcode", "release", ["clip.mkv"]),
        ("exit", 3),
    ]
