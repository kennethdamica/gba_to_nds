**v0.3.0 adds a desktop app: no command line required.**

One standalone desktop app per platform, supporting **Metroid Fusion** and
**Zelda: A Link to the Past**. Supply your own supported GBA ROM and BIOS;
no Python, Docker or emulator installation is required.

- Windows x64: extract the Windows ZIP and double-click **GBA DS.exe**.
- Apple Silicon macOS: extract the Mac ZIP and double-click **GBA DS.app**.
- Choose your game and BIOS, click **Create DS file**, and choose where to save.
  The app validates both inputs, keeps existing files, and shows SD-card instructions.
- Everything runs locally; no files are uploaded and no terminal is required.
- The optional `gba-ds-pack` CLI is also included. Run it with `--help` for commands.
- Experimental variants use the CLI with `--game` plus `--allow-unsupported-rom`.
  Compatibility checks still apply; each ROM hash has separate saves.

These archives contain the desktop app, CLI, usage guide, build provenance and
third-party notices. `SHA256SUMS` covers both downloads. **Do not upload your
ROM, BIOS, saves or generated game-containing NDS files to this release.**

CI rebuilds the DS runtimes and requires the locally gameplay-tested template
hashes. It tests the standalone GUI and CLI natively on Windows and macOS without game
data. Gameplay, touch controls, maps and save tests use private local inputs;
they are not run on GitHub. Synthetic variant tests do not establish general
ROM-hack compatibility.

Preview builds are unsigned on Windows and ad-hoc signed on macOS, without
Apple notarization. Physical-console and full native-Windows game-package
acceptance remain separate checks. Existing licensing findings and known
notices are retained in the source repository; this prerelease does not resolve
the documented upstream-permission questions.

Changes since v0.2.0 also include the Zelda reset/restart fixes, DS map timing
adjustments, and dungeon-map ownership handling already validated on `main`.
The desktop app reuses those locked runtimes. Existing save folders should be
kept when replacing an NDS file.
