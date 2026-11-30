# Developer setup

Run commands from the repository root. The complete build/emulator workflow
has been exercised on Apple Silicon macOS with Python 3.13, Git, Docker Desktop,
CMake and Xcode command-line tools. End users of the frozen packager do not need
these dependencies.

## Source-only checks

With Python 3.13 and Git installed:

```sh
python3 tools/check_repository.py
python3 -m unittest discover -s tests/public -v
```

These check public source contents, Python/JSON syntax, local Markdown links
and CLI behavior without game inputs. The GitHub workflow runs the same checks
on Ubuntu and Windows. It does not build the DS runtime or test gameplay.

## Build the validated runtime

Start Docker Desktop, then create a local environment:

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements-packager.txt
.venv/bin/python tools/build_baseline.py --clean
.venv/bin/python tools/build_dual_screen.py --hardware-diagnostics --clean
.venv/bin/python tools/build_dual_screen.py --game alttp --package-template --clean
```

The baseline script fetches the pinned GBARunner3 checkout and its submodule.
The enhanced build applies patches to a separate working copy. Docker provides
the pinned devkitARM toolchain; neither build needs a game ROM or BIOS.

The validated template is
`artifacts/hardware-runtime/sdcard/FusionTemplate.nds`. Use
`--hardware-diagnostics`: the separate non-diagnostic package template has a
known execution stall and is not the release template. The
[runtime lock](../release/packager/runtime-lock.json) pins both ABI 2 templates.
Zelda uses `artifacts/alttp-package-runtime/sdcard/ZeldaTemplate.nds`.
Do not update that lock just to make a changed build pass.

## Run and build the desktop app

The desktop app uses Python's Tkinter. Use a Python installation with Tcl/Tk
(the python.org Windows/macOS installers include it). Check with
`python -m tkinter`; Homebrew Python may need its matching `python-tk` package.
Tcl/Tk is bundled into the finished app; users install no Python dependencies.

```sh
python tools/gba_ds_app.py
python -m unittest discover -s tests/gui -v
```

The window tests require a desktop session (or `xvfb-run` on Linux). They test
error recovery without game data and additionally create both packages through
the window when local ROM/BIOS fixtures are available. The latter test is
explicitly skipped on public CI. Headless validation remains in `tests/public`.

The GUI shares the package builder and its atomic no-overwrite behavior with
the CLI. Its initial release accepts verified original games; experimental
variants remain available through the CLI. It never uploads input files.

## Build standalone packagers

For a native Apple Silicon Mac desktop app and CLI, using a Tcl/Tk-enabled venv:

```sh
.venv/bin/python tools/build_packager.py
```

For the Windows desktop app, run the same build script on Windows with
Tcl/Tk-enabled Python and the validated runtime artifacts. Release CI does this
natively. The ZIP contains `GBA DS.exe` and the optional `gba-ds-pack.exe`.
The Mac ZIP contains `GBA DS.app` and `gba-ds-pack`; framework symlinks are
preserved in the archive.

For a Windows **CLI-only** executable built locally on the Mac:

```sh
.venv/bin/python tools/build_windows_packager.py --output artifacts/packager
```

Both include the two validated game runtimes above. Outputs are placed under
`artifacts/packager/macos-arm64/` and `artifacts/packager/windows-x86_64/`, with
platform-specific preview ZIPs beside them. CLI-only ZIPs use the distinct
`gba-ds-cli-` prefix and cannot pass the desktop release audit. Existing platform output directories
are refused; use `--output artifacts/packager-next` for a subsequent build.

The Wine helper's NuGet Python does not include Tcl/Tk, so it explicitly uses
`--cli-only`. The Windows helper verifies downloaded Windows Python and wheel hashes, builds
an isolated Wine image, then freezes the executable with networking disabled.
The resulting executable requires neither Python nor Wine on Windows.
[The CLI guide](packager-cli.md) also covers native Windows freezing with an
already-built template and the limits of Wine-based testing.

Verify the frozen app outside the checkout with Python/PATH removed:

```sh
python tools/test_desktop_release.py --app "artifacts/packager/macos-arm64/GBA DS.app" \
  --output artifacts/desktop-smoke.json
```

On Windows, pass `artifacts/packager/windows-x86_64/GBA DS.exe` instead.
The check opens a real window, exercises background validation and error
recovery, checks bundled runtimes, then closes. CI runs it on both platforms.

## Generate a local game package

Supply your own original US Fusion ROM and original GBA BIOS. The end-user CLI
accepts explicit input paths; local regression scripts expect
`Metroid Fusion (USA).gba` and `gba_bios.zip` at the repository root.
Zelda and unified executable tests also expect
`Legend of Zelda, The - A Link to the Past & Four Swords (USA).gba`.
All game/firmware inputs and generated binaries are ignored.

```sh
.venv/bin/python tools/gba_ds_pack.py "Metroid Fusion (USA).gba" \
  --bios gba_bios.zip -o artifacts/my-package/Fusion.nds
.venv/bin/python tools/gba_ds_pack.py --inspect artifacts/my-package/Fusion.nds
.venv/bin/python -m unittest discover -s tests/package -v
```

The package suite explicitly skips when its local game inputs/runtime are
absent. Do not describe that skip as a successful game-packaging test.

Test the actual frozen Mac executable outside the checkout with an empty PATH:

```sh
.venv/bin/python tools/test_packager_cli.py \
  --executable artifacts/packager/macos-arm64/gba-ds-pack \
  --output artifacts/my-cli-test
```

For Windows, add `--test-output artifacts/my-windows-cli-test` to the Windows
build helper. Both test suites require the local game inputs above and a fresh
output directory. Full generated NDS files stay local.

## Patched emulator acceptance on macOS

Install the emulator dependencies and build the patched interpreter:

```sh
python3.13 tools/setup_emulator.py
.venv/bin/python tools/build_patched_emulator.py
.venv/bin/python tools/test_packaged_fusion.py \
  --package artifacts/my-package/Fusion.nds \
  --output artifacts/my-package-test
```

The setup script is Apple Silicon-specific. The tests use the patched libretro
core, not a downloaded stock melonDS app. Acceptance covers first extraction,
gameplay/map checks, subsequent launches, save preservation, interrupted
extraction and corrupt-package rejection. Every test output directory must be
new. Reports, screenshots, saves and memory snapshots stay under ignored local
artifact directories.

Only reuse a previous first-boot report with `--reuse-first-run` when the script
accepts its exact package, core and input hashes. Report that reuse explicitly.
For sector and display tests, see the [map guide](fusion-map.md). Interactive
macOS app setup and original probe commands remain in the
[development record](history/development-log.md); the GUI requires additional
local Qt and library dependencies and is not needed for CLI packaging.

## Runtime changes

The renderer reads original map assets from the supplied ROM at runtime.
Runtime files and integration patches are hashed into the template manifest.
Changing their content requires rebuilding and running relevant gameplay,
package/save and hardware tests before deliberately updating the release lock.
The tight ARM/ITCM/VRAM constraints are documented in the map and hardware guides.
