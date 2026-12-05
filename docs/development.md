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
.venv/bin/python tools/build_dual_screen.py --game emerald --package-template --clean
.venv/bin/python tools/build_dual_screen.py --game zeromission --package-template --clean
.venv/bin/python tools/build_dual_screen.py --game cotm --package-template --clean
.venv/bin/python tools/build_dual_screen.py --game hod --package-template --clean
.venv/bin/python tools/build_dual_screen.py --game aos --package-template --clean
```

The baseline script fetches the pinned GBARunner3 checkout and its submodule.
The enhanced build applies patches to a separate working copy. Docker provides
the pinned devkitARM toolchain; neither build needs a game ROM or BIOS.

The validated template is
`artifacts/hardware-runtime/sdcard/FusionTemplate.nds`. Use
`--hardware-diagnostics`: the separate non-diagnostic package template has a
known execution stall and is not the release template. The
[runtime lock](../release/packager/runtime-lock.json) pins the ABI 2 templates.
Zelda uses `artifacts/alttp-package-runtime/sdcard/ZeldaTemplate.nds`.
Emerald uses `artifacts/emerald-package-runtime/sdcard/EmeraldTemplate.nds`;
see [Emerald notes](emerald.md) for its map and emulator tests.
Zero Mission uses `artifacts/zeromission-package-runtime/sdcard/ZeroMissionTemplate.nds`;
see [Zero Mission notes](zeromission.md).
Castlevania uses the corresponding `cotm`, `hod`, and `aos` package-runtime
directories; see [Castlevania notes](castlevania.md) for map readers and tests.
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

Both include all validated game runtimes above. Outputs are placed under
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
For sector and display tests, see the [map guide](fusion-map.md). Emerald
needs the additional cache/prefetch support described in [Emerald notes](emerald.md);
its acceptance command is `tools/test_emerald.py`. Interactive
macOS app setup and original probe commands remain in the
[development record](history/development-log.md); the GUI requires additional
local Qt and library dependencies and is not needed for CLI packaging.

## Runtime changes

The renderer reads original map assets from the supplied ROM at runtime.
Runtime files and integration patches are hashed into the template manifest.
Changing their content requires rebuilding and running relevant gameplay,
package/save and hardware tests before deliberately updating the release lock.
The tight ARM/ITCM/VRAM constraints are documented in the map and hardware guides.

## Shared lid sleep

`runtime/sleep/` and `patches/gbarunner3-lid-sleep.patch` are installed by
`tools/build_dual_screen.py` for every game. Sleep is independent of the active
bottom-screen adapter and ROM identity. The baseline upstream build remains an
unmodified diagnostic control.

ARM7 reads the real lid switch and requests sleep through a dedicated 32-byte
mailbox, registered during the existing save-service setup exchange. No extra
startup IPC command is needed. ARM9 acknowledges in VBlank only when the
interrupted instruction is guest code, avoiding nested host IRQs during ROM-cache
or filesystem operations.
An ITCM assembly gate keeps the normal per-frame check out of the larger C++
helper, preserving Fusion's interrupt/render timing while the lid is open.
It flushes dirty SRAM and synchronizes the save file before parking. Audio FIFO
service continues during the short acknowledgement wait. ARM7 then mutes output,
turns off backlights, selects the slow power LED, and enters BIOS hardware sleep
with only the lid-open wake interrupt enabled. Opening restores the previous
power, volume and interrupt settings. Channel positions, buffers, timers, guest
RAM and display configuration are retained. A close/open during the handshake
is cancelled once ARM9 acknowledges, so neither CPU is stranded.

The implementation uses the DS register and BIOS interfaces directly because
GBARunner3 owns its IPC and interrupt services. Reference sequencing is documented
in [libnds ARM7 power management](https://github.com/devkitPro/libnds/blob/v1.8.0/source/arm7/system.c).
There is no timer/channel restart or blocking wake delay that would let the audio
mixer's sample counter run ahead of the paused guest. Bootstrap extraction is
allowed to finish before sleep becomes available.

Emerald applies `patches/gbarunner3-emerald-sleep.patch` after these shared
sources. Its handoff drains cartridge work and services the last sound request
before parking, then performs no more I/O until wake. ARM7 additionally checks
that filesystem IPC transaction counters match before sleeping. This addresses
a possible flashcart race reported during Birch's intro; physical confirmation
is still needed. The change is currently scoped to Emerald: applying it to
the baseline Fusion runtime changed its emulated timing before any lid event.
Fusion and Zelda retain their previously tested binary behavior.

After rebuilding the templates and generating local packages, run:

```sh
.venv/bin/python tools/test_lid_sleep.py --game fusion \
  --package artifacts/lid-sleep-itcm/Fusion.nds --output artifacts/fusion-sleep-test
.venv/bin/python tools/test_lid_sleep.py --game alttp \
  --package artifacts/lid-sleep-itcm/Zelda.nds --output artifacts/zelda-sleep-test
.venv/bin/python tools/test_emerald_intro_sleep.py \
  --package artifacts/emerald/Emerald.nds --output artifacts/emerald-intro-sleep-test
```

The test sends melonDS's actual L2+Y lid toggle, without modifying the sleep
mailbox. It checks normal gameplay first, repeated and rapid sleep/wake cycles,
frozen guest memory while closed despite input, resumed controls and audio, and
save preservation across relaunches. Fusion initializes backup save copies on
its first reboot: the suite compares against a boot without sleep, then requires
another sleep/relaunch to preserve the initialized save byte for byte. Zelda
item ownership is the existing isolated test fixture. Audio frame ranges are
recorded because sleeping cores may return
no samples rather than a fixed-length block of silence. The runtime link map
must match the package; `--runtime-map` selects a different build's map.

Hardware acceptance remains necessary: on DS Lite and 3DS/DSpico, verify both
backlights turn off, speaker/headphones go quiet, the power indicator sleeps,
and gameplay, maps, touch and audio resume after several minutes. Repeat during
gameplay, Emerald's Birch introduction, an in-game map, and immediately after saving, including a quick
close/reopen. Confirm the save survives restarting. Emulator assertions cannot
measure battery draw, physical wake timing, or flashcart behaviour.

## Proportion-preserving top-screen enlargement

Circle of the Moon is an exception: its normal build forces the centered
240×160 view on every console following a confirmed 3DS scrolling issue with
enlargement. The build manifest records `native_display: true`.

Current source chooses the display size once at runtime initialization, using
`Environment::IsDsiMode()`. DSi-mode launches (including the tested 3DS/DSpico
launch path) use 256×171 at (0,10). DS-mode launches retain 240×160 at (8,16).
The enlargement is 16/15 on both axes, rounding the height to a whole pixel.
It does not distinguish a DSi from a 3DS, and a 3DS launcher that enters DS mode
will retain the smaller view. It cannot change the 3DS operating system's outer
DS viewport or its START/SELECT original-resolution launch setting.

`runtime/display/DisplayScale.s` reads the completed capture in VRAM D and
writes the enlarged image to VRAM C. It uses nearest-neighbor sampling, keeps
black borders, and does not use guest DMA or graphics registers. Every eight
output rows it services the existing audio refill path with caller-saved
registers protected. C/D's staging/atlas tails and the bottom-screen artwork
remain untouched. `gDisplayScaleDebug` records frames, last start/end scanline,
maximum elapsed scanlines, and visible-scanout overruns. Fusion's hardware
runtime relocates only FatFs Unicode constants to main RAM to make room for
this executable VRAM code.

Build the original diagnostic with the same pinned devkitARM container used by
`build_dual_screen.py`, running `make` in `tests/nds_display_scale_probe`, then:

```sh
.venv/bin/python tools/test_display_scale.py --output artifacts/display-probe-test
```

This executes the production ARM scaler against an original gradient, checks
all output pixels and black borders, checks both VRAM tails and the source for
unwanted writes, and clobbers caller-saved registers in all 22 audio callbacks.
It requires no game or BIOS. Local evidence is in
`artifacts/display-scale/probe-verified/result.json`.

`test_lid_sleep.py`, `test_emerald.py`, `test_emerald_battle.py` and
`test_zeromission.py` accept `--enlarged`. They set the display mode in emulator
RAM after initialization, preserving real lid inputs and ordinary game code.
This exercises the same scaler at DS speed in the patched melonDS core; it
**does not test automatic DSi/3DS detection or physical-console performance**.
Run each game's acceptance with and without that flag. The checks cover borders,
active scaling, timing, audio-stack integrity, maps, sleep and save reuse;
Zelda also compares its enlarged pause menu with the native bottom artwork.
Emerald's battle suite additionally covers a grass encounter and its native
HBlank transition after sleep. Audio activity assertions do not certify
subjective sound quality.

Physical follow-up: on 3DS/DSpico, verify the wider top image in all four games,
no cropping or moving edges, stable Zelda world-map and Emerald battle
transitions, clear sound, and repeated sleep/wake. On DS Lite, verify that the
original view and timing remain intact. Local candidate packages and evidence
are kept under `artifacts/display-scale/`; no retail payloads enter the repo.

Local acceptance passed all four games at both sizes, plus Emerald's random
battle after sleep. The observed scaler maximum was 23 scanlines in the main
suites and 24 during the Emerald battle suite, with no recorded overruns.
`artifacts/display-scale/acceptance.json` consolidates the assertions. The Zelda
enlarged run's original screenshot comparison assumed a native-size top image;
`alttp-enlarged/revalidation.json` retains the other assertions and rechecks
the same captures with the corrected size-aware comparison. Emerald's intro
fixture now closes both pages of crate dialogue before walking out of the
truck. Clean builds reproduced all four tested template hashes exactly; see
`artifacts/display-scale/clean-reproduction.json` and the updated runtime lock.
