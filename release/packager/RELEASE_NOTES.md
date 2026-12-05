**v0.5.0 adds Metroid: Zero Mission and all three GBA Castlevania games. One packager now supports seven games.**

- **Metroid: Zero Mission:** native map artwork for all seven areas, with explored/downloaded map state, current-room highlighting and Samus's position. Creates `ZeroMission.nds`; the unlockable NES Metroid bonus is not supported.
- **Castlevania: Circle of the Moon:** explored castle map with current-room highlighting in `CircleMoon.nds`. Gameplay stays at its original centered 240×160 size on every console; this resolved reported vertical scrolling tearing on a 3DS and was also confirmed to look good on DS Lite.
- **Castlevania: Harmony of Dissonance:** explored castle map in `Harmony.nds`, with separate exploration tracking for Castle A and Castle B.
- **Castlevania: Aria of Sorrow:** explored castle map in `Aria.nds`. Off-map Chaotic Realm rooms do not show an invented castle map.
- **Display sizing:** other games enlarge proportionally to 256×171 on DSi-mode launches, including 3DS/DSpico. DS/DS Lite keeps 240×160. Broader hardware testing of enlargement remains open.
- All seven games share first-launch extraction, separate saves, lid sleep, and distinct flashcart icons/titles. Fusion, Zelda: A Link to the Past, and Pokemon Emerald remain supported. Castlevania maps are read-only; they do not add touch inventory controls.

**Upgrade:** regenerate your NDS with this version and replace the old NDS on
the SD card. Keep `_fusion`, `_alttp`, `_emerald`, `_zeromission`, `_cotm`, `_hod`
and `_aos`; they contain your saves and extracted files. Existing NDS files do
not update automatically. The previously tested native-size Circle NDS already
matches this release's runtime.

Download the Windows x64 ZIP or Apple Silicon macOS ZIP. Extract it and open
**GBA DS.exe** or **GBA DS.app**, choose your own supported GBA ROM and BIOS,
then choose where to save the NDS. No Python, Docker or emulator installation
is needed. Everything runs locally. The included `gba-ds-pack` CLI also supports
experimental variants using `--game` with `--allow-unsupported-rom`;
compatibility checks still apply.

The downloads contain the desktop app, CLI, instructions, provenance and
third-party notices. No game ROM, BIOS, save or game-containing NDS is included.
`SHA256SUMS` covers both platform ZIPs.

Validation includes patched melonDS opening gameplay, maps, intro/gameplay
sleep, extraction, repeat launches and save preservation. Runtime locks connect
clean builds to the locally tested packages. Circle's native-size display has
DS Lite/3DS confirmation; Zero Mission, Harmony and Aria still need hardware
testing. Complete playthroughs, late-game areas, alternate modes and broader
console/audio validation remain open. Native Windows/macOS CI tests the
standalone GUI and CLI without private game inputs; local Windows game-package
checks run under Wine.

This remains a preview: Windows binaries are unsigned; macOS binaries are
ad-hoc signed and not notarized. Existing licensing findings and notices remain
documented in the repository.
