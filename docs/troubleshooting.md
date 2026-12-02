# Troubleshooting

## The DS extractor reports a payload hash mismatch

The filename above the error identifies the payload being read from the NDS.
This check happens before the extracted temporary file is installed. The
message's suggestion to rebuild does not establish that the Mac package is
bad: a damaged copy or a flashcart/SD read problem can also cause it.

Replace the NDS on the SD card with the verified local package, retaining the
existing `_alttp` or `_fusion` folder and its separate save. Safely eject the
card before removing it. Do not delete the save to address this error.

For Zelda, validate the actual SD-card copy on the Mac:

```sh
.venv/bin/python tools/package_alttp.py --inspect '/Volumes/CARD/Zelda.nds'
```

Substitute the mounted card's name. Compare the reported package SHA-256 with
the original package's manifest. If the SD copy is valid but the DS still
rejects it, retain both files and the exact error/filename for a flashcart read
investigation; another identical rebuild alone will not resolve that cause.

## The packager rejects my input

Only original-revision **Metroid Fusion (USA)** is supported. Its SHA-1 is
`ca33f4348c2c05dd330d37b97e2c5a69531dfe87`; modified ROMs and other revisions
are rejected. The BIOS must match the original 16 KiB GBA BIOS. DS firmware is
not a substitute. A BIOS ZIP must contain exactly one 16 KiB file.

Use quoted paths when filenames contain spaces. `--list-games` lists supported
inputs and `--help` describes the options. Files are processed locally.

## The output already exists

Choose another `-o` filename or move the existing output yourself. The packager
never overwrites an existing NDS. With `--manifest`, the companion report must
also have a new destination. Check available disk space and write access if
creation fails for a new path.

## The console stops at a logo or boot stage

Use the current validated Hardware Test 5 runtime and a writable flashcart SD
with a compatible DLDI launcher. For the fallback launch path, the file must be
named `Fusion.nds` at the SD root. Keep the existing `_fusion` directory.

Record the test label, boot stage, DS/DSi mode, console, flashcart and launcher
version when reporting a problem. The earlier `01 CORE READY` freeze on
3DS/DSpico was fixed by preserving ARM interworking behavior; see the
[hardware investigation](hardware-debug.md).

DSi mode on a DLDI flashcart is distinct from launching through the console's
internal SD. The extractor does not support internal-SD mode.

## Zelda freezes after being left idle

A freeze was reported on DS Lite in the Lost Woods after obtaining the Master
Sword and leaving the console unattended for roughly 5–10 minutes. The lid was
open, the Save and Quit/map-fix candidate was in use, and music and touch also
stopped. Investigation is deferred at the maintainer's request; the cause is
unresolved and separate from the reproduced Save and Quit reset failure.
There is no inactivity timeout in the Zelda overlay.

For a reproducible investigation, retain the affected NDS and a copy of the
save at `/_alttp/<ROM-SHA1>/rom.sav`. Record the console model, build, whether
the lid was open or closed, the bottom-screen view, and whether music or touch
controls continued responding. A save near the affected location is more
useful than starting a new game, because the post-Master-Sword scene has not
yet been reproduced by the existing early-game fixtures. Saves stay private
and are not committed to the public repository.

Local DS-mode melonDS controls on the Save and Quit/map-fix candidate ran for
43,700 frames each, with more than ten minutes without input. The outdoor map
closed on B afterward and bottom-screen tabs responded. The house inventory
control entered a normal Zelda story dialogue and retained responsive bottom
tabs. Both crossed the touch-packet counter wrap, retained stable idle redraw
counts, reported no display-audio stack-guard faults, and preserved their saves.
The movement probes did not change position (story dialogue / house doorway),
so they do not establish unrestricted movement after idling. These controls
do not reproduce the reported location or physical console/lid behavior and
do not establish a fix. Local evidence: `artifacts/zelda-idle-debug/validation.json`.

## melonDS extracts successfully but gameplay is blank

Use the project's patched core. The tested stock interpreter mishandles ARM9
data aborts used by GBARunner3, so extraction can succeed while guest execution
fails. [Developer setup](development.md) explains how to build the patched core.
Also use the locked diagnostic runtime: the separate non-diagnostic template
has its own known execution stall.

## Closing the lid does not sleep

Regenerate the NDS with a build that includes shared lid sleep, then replace the
old NDS on the flashcart. Keep the `_fusion` and `_alttp` folders. Updating only
the desktop packager does not change an NDS already on the SD card. During first
extraction or startup, closing the lid defers sleep until the game runtime is
ready. Physical DS Lite and 3DS acceptance for this feature is still pending;
report the console, launcher and whether audio/backlights stop or resume.

## Where is my save?

The console writes a separate file:

```text
/_fusion/ca33f4348c2c05dd330d37b97e2c5a69531dfe87/rom.sav
```

ROM, BIOS and configuration extraction data live in the `v1/` directory under
the same ROM hash. Replacing the NDS preserves that save identity. Two packages
of the same supported ROM intentionally share the save. Keep the entire
`_fusion` directory when moving to another SD card; deleting it also deletes
your save. The save is not written into the NDS or the desktop packager.

## Windows preview status

The x64 executable is standalone and has passed Wine-based CLI tests. Native
Windows 10/11 validation and Authenticode signing remain open. Report the exact
Windows version and error text if it does not start. Wine is a developer build
tool here, not an installation requirement for Windows users.
