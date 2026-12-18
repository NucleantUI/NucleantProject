# Bundling Python

A Nucleant app is Swift. With `[python] enabled = true` in `nucleant.toml` it also carries Python: the Gradle and Xcode projects bundle CPython, its standard library and the packages of `pyproject.toml`, and hand the Python library to the Swift build so the app's Swift can link it.

```toml title="nucleant.toml"
[python]
enabled = true
```

It is off by default. With it off, nothing below is generated, downloaded or built: the projects are the same as before.

`nucleant` puts Python into the app. Starting it is the app's own Swift (see [The Swift side](#the-swift-side)).

---

## The files

```
MyApp/
├── nucleant.toml          # [python] enabled = true
├── pyproject.toml         # the packages the app bundles
├── .python-version        # which Python, written by uv
├── Package.swift
├── Sources/MyApp/         # the app's Swift
└── src/my_app/            # the app's Python
    └── __init__.py
```

### pyproject.toml

`[project] dependencies` are what the app bundles, together with the project's own Python package in `src/`:

```toml title="pyproject.toml"
[project]
name = "my-app"
version = "0.1.0"
requires-python = ">=3.13"
dependencies = [
    "six",
]

[dependency-groups]
dev = [
    "nucleant-project",
]
```

- The `nucleant` tool is a **dev** dependency (`uv add --dev`), so it stays out of the app.
- `requires-python` has to include the Python of `.python-version`.
- Packages are installed with `uv pip install` for each platform slice, so a package with extension modules needs a wheel for that platform (Android per ABI, iOS, macOS) on one of the project's indexes.

### .python-version

The app bundles the Python of `.python-version`, the file uv writes for the project. `nucleant` reads it only when Python is enabled.

| `.python-version` | Bundled |
|---|---|
| `3.13` | the default 3.13 release for each platform |
| `3.14` | the newest 3.14 release `nucleant` has a build for |
| `3.13.11` | exactly that release, on every platform |
| missing | the default, 3.13 |
| a version `nucleant` has no build for | an error that lists the supported ones |

uv writes the file when it creates the project, before `nucleant` is added to it. `uv init --bare`, the command of [New Project](../getting-started/new-project.md), leaves it out, so a project that bundles Python asks for it:

```bash
uv init --bare --python 3.13 --pin-python MyApp && cd MyApp
uv add --dev git+https://github.com/NucleantUI/NucleantProject
uv run nucleant init
```

uv writes `.python-version` and a `requires-python` for the same Python. A plain `uv init MyApp` writes both too, for the Python uv picks.

---

## Where Python is in the app

The Python home is a `python` folder with the layout of a regular Python prefix, the same on every platform:

```
python/
├── lib/python3.13/              # the standard library
│   └── lib-dynload/             # its extension modules
└── site_packages/               # the project's packages
```

| Platform | `python/` is in | Python library |
|---|---|---|
| Android | the app's files directory, the path in `NUCLEANT_APP_PATH` | `libpython3.13.so`, one of the APK's native libraries |
| iOS | the app bundle | `Python.framework` in the app's `Frameworks` |
| macOS `.app` | `Contents/Resources` | `Python.framework` in `Contents/Frameworks` |

On macOS `site_packages` has one folder per architecture (`site_packages/arm64`, `site_packages/x86_64`).

---

## Android (Gradle)

`nucleant android generate` (and `run`, `archive`) with Python on:

1. Installs CPython for Android for each ABI in `[android] archs`, as a ready build from the package index, once per machine.
2. Installs the project and its dependencies into `project_dist/gradle/site_packages/<abi>`.
3. Stages `project_dist/gradle/python`: `lib/<abi>` (libpython and the libraries it loads), `lib-dynload/<abi>`, and `stdlib` (the standard library's Python files, once).

The Gradle build then:

- runs each ABI's `swift build` with `-Xlinker -L<project_dist/gradle/python/lib/<abi>>`, so a Swift target that links `python3.13` finds it;
- packages `python/lib/<abi>` as native libraries of the APK;
- zips the standard library, `lib-dynload` and `site_packages` into one raw resource (`nucleant_python.zip`), with the Python files compiled to `.pyc`.

The generated `MainActivity` unpacks the zip into `<files>/python` on the first start after an install or update, before it starts the app's Swift.

!!! note "`[[android.services]]`"
    Background services are not generated. A Nucleant app has no service that runs Python yet.

## iOS and macOS (Xcode)

`nucleant apple xcode generate` (and the `ios`, `sim` and `macos --xcode` commands) with Python on:

1. Downloads `Python.xcframework` for the pinned version into `project_dist/xcode/Frameworks`.
2. Before a build (`run`, `archive`), installs the project and its dependencies into `project_dist/xcode/site_packages/<slice>`.
3. Adds to the app target: the framework as a dependency (linked and embedded), and three build phases: **Install App Module** (the project's own package again, so an edit to its Python reaches the next build), **Install Python modules** (the standard library and `site_packages` into the app, compiled to `.pyc` in Release) and **Sign Python Binary Modules**.

Xcode puts the framework on the search path of every target in the build, the Swift packages included, so a package that links the `Python` framework finds it.

!!! note "`apple macos run` is the `.app`"
    With Python enabled, `nucleant apple macos run` builds and runs the `.app` through the Xcode project, with or without `--xcode`: `swift run` would start an executable with no Python beside it. `nucleant linux run` is still `swift run` and bundles nothing.

---

## The Swift side

The app's `Package.swift` declares the Swift package it reaches Python's C API through, like any other dependency. That package only has to link Python by name (`python3.13` on Android, the `Python` framework on Apple platforms). The builds above supply the library.

[CPython](https://github.com/Py-Swift/CPython) is such a package:

```swift title="Package.swift"
let dependencies: [Package.Dependency] = [
    .package(url: "https://github.com/NucleantUI/NucleantUI.git", .upToNextMinor(from: "0.3.2")),
    .package(url: "https://github.com/Py-Swift/CPython.git", .upToNextMinor(from: "313.11.1")),
]

let appDependencies: [Target.Dependency] = [
    .product(name: "NucleantUI", package: "NucleantUI"),
    .product(name: "CPython", package: "CPython"),
]
```

CPython 313.x is Python 3.13, the Python `.python-version` then has to name.

!!! warning "One Python.xcframework"
    A Swift package that ships its own `Python.xcframework` as a binary target collides with the project's in Xcode (`Multiple commands produce … Python.framework`). CPython links the framework by name from 313.11.1 on; 313.11.0 and older ship their own.

Starting Python is then a matter of pointing it at the `python` folder:

```swift title="Sources/MyApp/PythonRuntime.swift"
import CPython
import Foundation

@MainActor
final class PythonRuntime {
    /// `python/` under the app's files: `NUCLEANT_APP_PATH` on Android,
    /// the bundle's resources on iOS and macOS.
    var home: String {
        let root = ProcessInfo.processInfo.environment["NUCLEANT_APP_PATH"]
            ?? Bundle.main.resourcePath
            ?? "."
        return root + "/python"
    }

    func start() {
        guard Py_IsInitialized() == 0 else { return }
        var config = PyConfig()
        PyConfig_InitIsolatedConfig(&config)
        defer { PyConfig_Clear(&config) }
        var configHome = config.home
        _ = PyConfig_SetBytesString(&config, &configHome, home)
        config.home = configHome
        _ = Py_InitializeFromConfig(&config)

        // The project's packages. The macOS app has a folder per architecture.
        PyRun_SimpleString("""
        import os, platform, site, sys
        _site = os.path.join(sys.prefix, "site_packages")
        _arch = os.path.join(_site, platform.machine())
        site.addsitedir(_arch if os.path.isdir(_arch) else _site)
        """)
    }
}
```

After that, `import my_app` works from any Python the app runs.
