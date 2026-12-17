# NucleantProject

`nucleant` builds and runs [NucleantUI](https://github.com/NucleantUI/NucleantUI)
apps on Android, iOS, macOS and Linux from one `nucleant.toml`. It is the
successor of ksproject: same pipeline, Swift instead of Python.

The wheel is `nucleant-project`; the module and command are `nucleant`.

## Start a project

```sh
uv init --bare MyApp && cd MyApp
uv add --dev nucleant-project          # or: uv add --dev ../NucleantProject
uv run nucleant init
uv run nucleant toolchain install      # swiftly, Swift 6.3.3, Swift SDKs
```

`init` writes `nucleant.toml`, a starter app in `Sources/<App>/`,
`.swift-version`, the Android templates and the app's `Package.swift`. It
never overwrites existing files.

## Run

Every platform has one `run`: build, install, launch.

```sh
uv run nucleant apple macos run          # swift run   (--xcode: the .app via Xcode)
uv run nucleant linux run                # swift run
uv run nucleant android run              # Gradle + Swift cross-compile, install, launch
uv run nucleant android run --name Pixel --logcat
uv run nucleant apple sim run --name "iPhone 17"
uv run nucleant apple ios run            # first connected device
```

Distribution: `nucleant android archive release --bundle`, `nucleant android
sign`, `nucleant android genkey`, `nucleant apple {ios,macos} archive
--upload`, and `create-action` for tag-triggered GitHub workflows.

## Configuration

Only `nucleant.toml` is read. Its root is what `[tool.nucleant]` in
pyproject.toml will be later; pyproject.toml is there for uv to track the
tool.

| table | |
| --- | --- |
| root | `app_name`, `bootstrap` (`nucleantui`), `command_plugins` |
| `[toolchain]` | `swift` (default `6.3.3`), `swiftly`, `android_sdk`, `wasm_sdk` |
| `[swift]` | `target`, `entry`, `package`, `android_package`, `[swift.env]` |
| `[android]` | package name, archs, API levels, NDK, signing-free build settings, hooks |
| `[ios]`, `[macos]` | bundle id, deployment target, version, info_plist, entitlements, team |
| `[linux]`, `[wasm]` | platform switches (`[wasm]` makes `toolchain install` fetch the wasm SDK) |
| `[python]` | `enabled` — bundle Python with the app (off by default) |

## The app's Package.swift

The app is the Swift package at the project root. It belongs to the project:
`init` writes a starter one and nucleant never rewrites it. NucleantUI and
every other dependency are declared there, with whatever version rules and
environment switches they need. nucleant.toml lists no packages. Every
platform builds from it:

- **macOS / Linux**: `swift run` in it.
- **Android**: the generated `project_dist/gradle/swift` package holds
  swift-java and the JNI bridge only. It depends on the app's package with
  `.package(path: "../../..")` and links `[swift] target` as a library.
  Gradle runs `swift build` with `ANDROID_BUILD=1`, and the starter manifest
  turns the target into a library under it (an executable otherwise), the
  same signal every Nucleant package reads. `[swift] entry` is the
  `NucleantApp` type the Activity starts. The Android bridge constructs it
  from outside the module, so it is `public` with a `public init()`.
- **iOS / the macOS .app**: the Xcode project compiles the target's sources
  and depends on the packages the target uses, as
  `swift package dump-package` reports them.

## Toolchain

- **swiftly** is installed if missing (user-level, no shell-profile edits).
- **Swift** `[toolchain] swift` is installed with swiftly and invoked by
  absolute path (`+6.3.3`), so the global default toolchain is untouched.
- **Swift SDKs** for Android and wasm are installed with `swift sdk install`,
  using the checksum swift.org publishes for that release. The Android one is
  installed on the first `android run`; both via `toolchain install`.
- **Android SDK/NDK/Java** are found or installed as ksproject did, under
  `~/.nucleant` (`global_tools = true`) or `./.nucleant`.

## The Python layer

Optional: `[python] enabled = true` in `nucleant.toml`. The Gradle and Xcode
projects then bundle CPython (the version in `.python-version`, 3.13 without
one), its standard library and the packages of `pyproject.toml`, and hand the
Python library to the Swift build:

- **Android**: each ABI's `swift build` gets `-Xlinker -L` for the folder with
  that ABI's `libpython`, which is also packaged into the APK. The standard
  library and the packages are one zip, unpacked on the first start.
- **iOS / the macOS .app**: the app target depends on `Python.xcframework`,
  so every target in the build finds the `Python` framework, and build phases
  install the standard library and the packages into the app.

The app gets a `python` folder laid out as a regular Python prefix
(`python/lib/python3.13`, `python/site_packages`). Starting Python is the
app's own Swift. With `enabled = false` none of it is generated.
