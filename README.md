# GBA DS

Create a dual-screen DS game from your own GBA ROM and BIOS. The GBA DS desktop
app combines them with an enhanced GBARunner3 runtime into one NDS file, with
gameplay on the top screen and a live map or inventory on the bottom screen.
One packager supports all seven games on Apple Silicon macOS and Windows x64.

**v0.5.0 adds Metroid: Zero Mission and all three GBA Castlevania games.**

## Supported games

| Game | Bottom screen | Generated file |
| --- | --- | --- |
| **Metroid Fusion** | Live exploration map for Main Deck and all six sectors | `Fusion.nds` |
| **The Legend of Zelda: A Link to the Past** | Touch inventory, world maps and dungeon maps | `Zelda.nds` |
| **Pokemon Emerald** | Hoenn region-map artwork and live trainer marker | `Emerald.nds` |
| **Metroid: Zero Mission** | Native map artwork for all seven areas, with current-room highlighting | `ZeroMission.nds` |
| **Castlevania: Circle of the Moon** | Explored castle map and current-room highlighting | `CircleMoon.nds` |
| **Castlevania: Harmony of Dissonance** | Explored maps with separate Castle A/B tracking | `Harmony.nds` |
| **Castlevania: Aria of Sorrow** | Explored castle map and current-room highlighting | `Aria.nds` |

All seven adapters include lid sleep, first-launch extraction and separate saves.
See the [Emerald](docs/emerald.md), [Zero Mission](docs/zeromission.md) and
[Castlevania](docs/castlevania.md) notes for revision requirements and test limits.
Zelda support covers the A Link to the Past adventure, not Four Swords.

DS/DS Lite uses the original centered 240×160 picture. DSi-mode launches,
including 3DS/DSpico, enlarge gameplay proportionally to 256×171 without cropping.
**Circle of the Moon always uses 240×160**: the native-size view resolved reported
vertical scrolling tearing on a 3DS and also looked good on DS Lite. Harmony and
Aria hardware testing is pending. Broader testing of the enlarged view remains
open for the other games.

> **Preview status:** packagers target Apple Silicon macOS and Windows x64.
> [Downloads and releases](https://github.com/kennethdamica/gba_to_nds/releases). Licensing status and platform-test limits are documented in
> [release readiness](docs/releasing.md). This repository
> contains source and build instructions, not a game ROM, BIOS, or generated NDS.

## Create the NDS ROM

Download the ZIP for your operating system from
[Releases](https://github.com/kennethdamica/gba_to_nds/releases) and
extract it first. Desktop builds contain **GBA DS.exe** (Windows x64) or
**GBA DS.app** (Apple Silicon Mac). Older CLI-only downloads do not contain the
desktop app. No terminal, Python, Docker, Wine, compiler, or emulator is needed
to use the desktop app. Supported games share the same window; older downloads
may not include the newest adapter. Run `--list-games` to check a build.

1. Double-click **GBA DS.exe** or **GBA DS.app**.
2. Click **Choose file…** under **Choose your game**, and select your `.gba` file.
   The app identifies the game and checks that its version is supported.
3. Choose your **GBA BIOS** file (or its ZIP). The app checks it automatically.
4. Click **Create DS file…**, choose a destination, and save. The suggested name
   is the game-specific NDS filename shown by the app. Existing files are kept; choose another name
   or folder if a package already exists there.
5. Click **Open containing folder**, then follow the console steps below.

Files are processed locally and never uploaded. The app does not include or
download game ROMs or BIOS files. If a step fails, it explains what to do next;
**Copy diagnostic details** provides technical information for a bug report
(review local file paths before sharing).

You provide:

- **Metroid Fusion (USA), original revision**, 8 MiB; ROM SHA-1
  `ca33f4348c2c05dd330d37b97e2c5a69531dfe87`.
- Or **A Link to the Past & Four Swords (USA), revision 0**, 8 MiB; ROM SHA-1
  `a272055abbbf6c26b0cd54c87395d01699589161` (ALttP adventure).
- Or **Pokemon Emerald (USA, Europe), revision 0**, 16 MiB; ROM SHA-1
  `f3ae088181bf583e55daf962a92bb46f4f1d07b7`.
- Or **Metroid: Zero Mission (USA), revision 0**, 8 MiB; ROM SHA-1
  `5de8536afe1f0078ee6fe1089f890e8c7aa0a6e8`.
- Or one of the three **Castlevania GBA games, USA revision 0**, 8 MiB;
  see the [exact hashes and output names](docs/castlevania.md).
- The original **16 KiB GBA BIOS**, as `bios.bin` or a ZIP containing that file.

### Optional command-line interface

The same download includes `gba-ds-pack` for advanced users. To build the app
yourself, follow the [developer guide](docs/development.md).

Windows PowerShell:

```powershell
.\gba-ds-pack.exe "Metroid Fusion (USA).gba" --bios bios.bin -o Fusion.nds
```

macOS Terminal:

```sh
./gba-ds-pack "Metroid Fusion (USA).gba" --bios bios.bin -o Fusion.nds
```

The game is detected automatically. `-o` selects a destination; it defaults to
a game-specific filename in the current directory (for example, `Aria.nds`). Existing output files are
refused and inputs are left unchanged. Unknown hashes are rejected by default.
To try a variant, use the game key from `--list-games` with `--game <key>` and
`--allow-unsupported-rom`. Compatibility checks still apply; passing them does
not guarantee a modified ROM works. Each ROM hash gets a separate save folder.

Use `--help`, `--list-games`, or `--inspect Fusion.nds` for more information.
The [CLI guide](docs/packager-cli.md) covers JSON output, optional manifests,
build provenance and validation.

## Run on your console

1. Copy the generated NDS file to the flashcart SD root, keeping its default filename.
2. Keep existing game data folders and saves: `_fusion`, `_alttp`, `_emerald`,
   `_zeromission`, `_cotm`, `_hod`, and `_aos`.
   Leave about **9 MiB** free beyond the NDS file for extraction, or **17 MiB** for Emerald.
3. Launch through a compatible DLDI flashcart launcher. First launch extracts
   the bundled data; subsequent launches verify and reuse it.

Saves are separate files on the SD card, so replacing the NDS does not replace
your save. The Fusion runtime identifies itself as **Hardware Test 5** during
startup. See [troubleshooting](docs/troubleshooting.md) for boot and save details.

All seven games include shared **lid sleep**: close the lid to suspend gameplay and
audio, then open it to resume. Sleep waits until extraction/runtime startup and
active storage work have finished. Existing NDS files must be regenerated to
get runtime updates; keep their save folders. Emulator sleep checks cover all seven games;
Emerald gameplay, in-game sleep, and the random-encounter transition fix have
been reported working on DS Lite with DSpico. Broader console coverage and
intro-sleep confirmation remain separate checks.

## Compatibility and testing

| Component | Current evidence |
| --- | --- |
| 3DS with DSpico, DSi mode | Boot fix and subsequent display/map changes reported working on the maintainer's console |
| Original DS / DS Lite | DS Lite gameplay reported working; original DS remains unverified |
| Apple Silicon macOS packager | Native executable tested on macOS 14.4 |
| Windows x64 packager | Seven-game local checks under Wine; CI tests the ROM-free CLI natively on Windows |
| Patched melonDS on macOS | Gameplay, maps, package extraction, repeat launch, saves, and lid sleep tested; Emerald needs the current cache/prefetch patch |
| Pokemon Emerald on physical consoles | DS Lite gameplay and in-game sleep reported working; revised Birch-intro sleep needs a hardware retest |
| Zero Mission on physical consoles | Hardware testing pending; emulator coverage is described in the adapter notes |
| Castlevania on physical consoles | Circle's native-size view confirmed on DS Lite/3DS; Harmony/Aria testing pending; see adapter notes |
| Stock melonDS | The tested stock build fails this runtime path; use the project's patched core |

Sector tests use controlled emulator warps after gameplay begins. They do not
establish full-game compatibility or physical-console performance. DSi internal
SD launching is not supported by the extractor. Preview executables are not
Developer ID/notarized or Authenticode-signed releases.

## Development

The DS runtime is ARM C/C++ and assembly layered over pinned GBARunner3 sources.
Python provides packaging, builds and local emulator automation. Windows builds
use Windows Python/PyInstaller under Wine; the finished `.exe` is self-contained.

| Location | Contents |
| --- | --- |
| [`runtime/`](runtime/) | Map renderer, first-launch extraction and boot diagnostics |
| [`patches/`](patches/) | GBARunner3 integration and melonDS fixes |
| [`tools/`](tools/) | Build, packaging and emulator scripts |
| [`tests/`](tests/) | Original diagnostic programs, input scripts and host tests |
| [`release/packager/`](release/packager/) | Runtime/dependency locks and distribution notices |
| [`docs/`](docs/README.md) | Setup, architecture, validation and historical research |

Start with [development setup](docs/development.md) and
[contribution guidelines](CONTRIBUTING.md). Downloaded dependencies, local game
fixtures, saves and generated artifacts are ignored. Public CI checks source
files and the CLI without game data; gameplay tests run locally with supplied
inputs. Pushes to `main` also build tested packager artifacts; version tags
automatically publish prereleases. See [GitHub and release automation](docs/github-setup.md).

## Credits and licensing

Built on [GBARunner3](https://github.com/Gericom/GBARunner3),
[libtwl](https://github.com/Gericom/libtwl), devkitARM/libnds and FatFs. Emulator
work uses [melonDS DS](https://github.com/JesseTG/melonds-ds) and
[melonDS](https://github.com/melonDS-emu/melonDS). The adapter references pinned
[Metroid Fusion decompilation definitions](https://github.com/metroidret/mf/tree/8614cc3eec194092cd756d6382c879b4c2ab4967);
map graphics are read from the user's ROM at runtime.

See [licensing status](LICENSING.md) and
[third-party notices](release/packager/THIRD_PARTY_NOTICES.txt). No project
license has been selected yet; a public repository is not itself a grant of
redistribution rights. This project is independent of Nintendo.
