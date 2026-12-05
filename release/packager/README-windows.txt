gba-ds-pack 0.5.0 — preview

On Windows, no Wine installation is needed.
The GBA DS desktop app supports seven games: Metroid Fusion, Zelda: A Link to
the Past (ALttP adventure), Pokemon Emerald, Metroid: Zero Mission, and
Castlevania: Circle of the Moon, Harmony of Dissonance, and Aria of Sorrow.
Supply your own ROM and GBA BIOS.
No Python, Docker, emulator or compiler installation is needed. Works offline.
No game ROM, game graphics or BIOS is included.

START HERE (Windows x64)

1. Extract the ZIP, then double-click GBA DS.exe.
2. Choose your game .gba file. The app detects and checks the game.
3. Choose your GBA BIOS .bin file or ZIP.
4. Click Create DS file, then choose where to save it.
5. Click Open containing folder and copy the file to your flashcart SD card.

Everything runs locally. No terminal is needed. Existing files are kept;
choose a different filename or folder if the destination already exists.
Copy diagnostic details provides information for support; review paths before sharing.
Developer CLI-only builds omit GBA DS.exe; use the commands below for those.
This preview is not Authenticode-signed. See the release status below.

OPTIONAL COMMAND LINE (PowerShell)

  .\gba-ds-pack.exe "Metroid Fusion (USA).gba" --bios bios.bin -o Fusion.nds
  .\gba-ds-pack.exe "Zelda ALttP (USA).gba" --bios bios.bin -o Zelda.nds

The game is detected by SHA-1. Supported originals are US revision 0. Fusion,
Zelda, Zero Mission and the Castlevania games are 8 MiB; Emerald USA/Europe is
16 MiB. Run --list-games for the exact hashes. The original 16 KiB GBA BIOS
can be a .bin or ZIP containing exactly one such file.

EXPERIMENTAL VARIANTS

  .\gba-ds-pack.exe "Zelda variant.gba" --bios bios.bin --game alttp --allow-unsupported-rom -o Zelda.nds

Use --game fusion for Fusion variants. Unknown hashes are rejected by default.
The override still checks game, region, revision, size, header and protected
adapter code/data. Zelda graphics used by the adapter also have bounds checks.
It does not support arbitrary hacks, expanded ROMs, other regions or revisions.
Passing these checks is not a compatibility guarantee. Some cosmetic or text
variants may work; engine/inventory changes are deliberately rejected.

Each distinct ROM SHA-1 has separate extracted files and saves. An experimental
variant never automatically imports the original game's save. Integrity checks
still verify the actual supplied ROM during extraction and on subsequent boots.

OUTPUT AND DS USE

Use -o to choose any destination. Defaults are Fusion.nds, Zelda.nds, Emerald.nds, ZeroMission.nds,
CircleMoon.nds, Harmony.nds or Aria.nds in your
current directory. Existing output files are never overwritten; inputs are read
only. --manifest writes a build report; --json prints machine-readable results.
--inspect FILE.nds verifies a package. --help lists all options.
Exit codes: 0 success, 1 input/file error, 2 usage error, 130 cancellation.

Copy the generated NDS to the flashcart SD root as Fusion.nds, Zelda.nds, Emerald.nds, ZeroMission.nds,
CircleMoon.nds, Harmony.nds or Aria.nds.
A compatible DLDI launcher and writable SD are required. Leave about 9 MiB extra
free for extraction (17 MiB for Emerald). Later launches verify and reuse the extracted files.
Keep _fusion, _alttp, _emerald, _zeromission, _cotm, _hod and _aos when replacing packages. Saves live at:

  _fusion/<actual ROM SHA-1>/rom.sav
  _alttp/<actual ROM SHA-1>/rom.sav
  _emerald/<actual ROM SHA-1>/rom.sav
  _zeromission/<actual ROM SHA-1>/rom.sav
  _cotm/<actual ROM SHA-1>/rom.sav
  _hod/<actual ROM SHA-1>/rom.sav
  _aos/<actual ROM SHA-1>/rom.sav

Verified originals retain their previous save paths. Do not redistribute your
generated NDS; it contains your game and BIOS.

RELEASE STATUS

Apple Silicon build: ad-hoc signed, not Developer ID signed or notarized.
Windows x64 has a separate executable. Local packaging tests run under Wine;
CI tests the ROM-free CLI on native Windows. Game-package acceptance with user
inputs and Authenticode signing remain outstanding.
Redistribution terms and project licensing remain unresolved as described in
THIRD_PARTY_NOTICES.txt. This is a preview; the documented licensing findings remain unresolved.

Version 0.5.0 adds Metroid: Zero Mission (USA), revision 0:
SHA-1 5de8536afe1f0078ee6fe1089f890e8c7aa0a6e8. The output is ZeroMission.nds;
use --game zeromission with --allow-unsupported-rom only for experimental variants.
The bottom screen uses native area-map artwork and tracks Samus. Physical-console
validation is pending. The unlockable NES Metroid bonus is not supported.

Gameplay enlarges to 256x171 on DSi-mode launches, including
3DS/DSpico, preserving proportions without cropping. DS/DS Lite keeps 240x160.
Circle of the Moon always uses 240x160; the user confirmed this resolves
vertical scrolling tearing on a 3DS. Bottom-screen controls and artwork are
unchanged. Other games still need physical 3DS validation of the enlarged view.

Castlevania support (USA revision 0): Circle of the Moon, Harmony of Dissonance,
and Aria of Sorrow. The lower screen shows a scrolling explored map with the
current room highlighted. Harmony tracks Castle A and Castle B separately.
The game ROM provides map geometry; no game assets are shipped in this app.
Circle's native-size view is confirmed on DS Lite/3DS. Harmony and Aria still
need physical-console testing; full-playthrough coverage is pending for all three.
