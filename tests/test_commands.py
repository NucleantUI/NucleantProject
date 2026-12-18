from __future__ import annotations

from pathlib import Path

import pytest

from nucleant.cli import NucleantCLI
from nucleant.commands import apple, linux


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

    args = NucleantCLI().parse(["apple", "macos", "run", *argv])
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
    assert _macos_run(project, monkeypatch, "--xcode", "--", "clip.mkv") == [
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


@pytest.mark.parametrize(
    ("argv", "variant", "app_args"),
    [
        ([], "debug", []),
        (["release"], "release", []),
        (["--", "clip.mkv"], "debug", ["clip.mkv"]),
        (["--", "--flag", "value"], "debug", ["--flag", "value"]),
        (["release", "--", "a", "b"], "release", ["a", "b"]),
        # Only the first `--` is the command's; a later one is the app's.
        (["--", "a", "--", "b"], "debug", ["a", "--", "b"]),
        (["--"], "debug", []),
    ],
)
def test_macos_run_arguments_after_the_dashes_go_to_the_app(
    project: Path, monkeypatch: pytest.MonkeyPatch, argv: list[str], variant: str, app_args: list[str]
):
    assert _macos_run(project, monkeypatch, *argv) == [
        ("swift run", "macos", variant, app_args),
        ("exit", 4),
    ]


@pytest.mark.parametrize(
    ("argv", "variant", "app_args"),
    [
        ([], "debug", []),
        (["--", "clip.mkv"], "debug", ["clip.mkv"]),
        (["release", "--", "--flag"], "release", ["--flag"]),
    ],
)
def test_linux_run_arguments_after_the_dashes_go_to_the_app(
    project: Path, monkeypatch: pytest.MonkeyPatch, argv: list[str], variant: str, app_args: list[str]
):
    calls: list[tuple] = []

    def swift_run(self, host: str, configuration: str = "debug", app_args: list[str] | None = None) -> int:
        calls.append((host, configuration, app_args))
        return 0

    monkeypatch.chdir(project)
    monkeypatch.setattr(linux.DesktopProject, "run", swift_run)
    args = NucleantCLI().parse(["linux", "run", *argv])
    assert args.func(args) == 0
    assert calls == [("linux", variant, app_args)]


def test_dashes_stay_argparse_s_for_other_commands(tmp_path: Path):
    # `init` takes no app arguments: `--` only ends its options.
    args = NucleantCLI().parse(["init", "--", "-odd-name"])
    assert args.path == "-odd-name"
