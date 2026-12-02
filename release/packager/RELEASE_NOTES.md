**v0.4.0 adds Pokemon Emerald and lid sleep for all three games.**

- **Pokemon Emerald:** create `Emerald.nds` with the game's Hoenn map artwork,
  location label and live trainer marker on the bottom screen. Supports the
  original English USA/Europe revision 0 ROM.
- **DS Lite encounter fix:** handles Emerald's split-screen battle transition
  directly on the DS. The reported random-encounter crash is confirmed fixed
  on DS Lite with DSpico.
- **Lid sleep:** suspend gameplay and audio by closing the lid, then reopen to
  resume. Included for Emerald, Metroid Fusion and Zelda: A Link to the Past.
  Emerald also includes the revised storage/audio handoff for intro sleep.
- The desktop app and optional CLI now recognize all three games. Each platform
  still uses one packager, with no Python, Docker or emulator installation needed.

**Upgrade:** regenerate your NDS with this version and replace the old NDS on
the SD card. Keep `_emerald`, `_fusion` and `_alttp`; they contain your saves
and extracted files. Existing NDS files do not update automatically.

Download the Windows x64 ZIP or Apple Silicon macOS ZIP. Extract it and open
**GBA DS.exe** or **GBA DS.app**, choose your own supported GBA ROM and BIOS,
then choose where to save the NDS. Everything runs locally. The included
`gba-ds-pack` CLI also supports experimental variants using `--game` with
`--allow-unsupported-rom`; compatibility checks still apply.

The downloads contain the desktop app, CLI, instructions, provenance and
third-party notices. No game ROM, BIOS, save or game-containing NDS is included.
`SHA256SUMS` covers both platform ZIPs.

Validation includes local emulator battles, maps, intro/in-game sleep,
save/relaunch preservation and clean runtime reproduction. Emerald gameplay,
in-game sleep and the encounter fix have DS Lite/DSpico reports. Intro-sleep
confirmation, broader console testing and complete playthroughs remain open.
CI builds and tests the standalone GUI and CLI on native Windows and macOS;
private game inputs and gameplay tests are not uploaded to GitHub.

This remains a preview: Windows binaries are unsigned; macOS binaries are
ad-hoc signed and not notarized. The existing licensing findings and notices
remain documented in the repository.
