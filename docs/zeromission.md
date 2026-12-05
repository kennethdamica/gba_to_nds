# Metroid: Zero Mission adapter

Version 0.5.0 supports the main adventure in **Metroid: Zero Mission (USA),
revision 0** (`BMXE`, 8 MiB, SHA-1
`5de8536afe1f0078ee6fe1089f890e8c7aa0a6e8`). Physical DS/DS Lite/3DS testing is pending. The unlockable NES Metroid bonus is not supported.

Gameplay is centered at 240×160 in DS mode and enlarged proportionally to
256×171 in DSi mode (including 3DS/DSpico). The
bottom screen shows the current area's native map artwork: Brinstar, Kraid,
Norfair, Ridley, Tourian, Crateria and Chozodia. It follows Samus vertically,
highlights the current room in gold and Samus's cell in white. It uses the
native explored/downloaded map state rather than revealing the entire world.
The bottom screen is blank before gameplay, during cutscenes and transitions,
and while the native pause menu is open. There are no touch controls.

## Build and package

Use the setup in [development](development.md), then:

```sh
.venv/bin/python tools/build_dual_screen.py --game zeromission --package-template --clean
.venv/bin/python tools/gba_ds_pack.py "Metroid - Zero Mission (USA).gba" \
  --bios gba_bios.zip -o artifacts/zeromission/ZeroMission.nds --manifest
```

The unified desktop app and CLI detect this ROM automatically. The generated
file has a distinct gold/orange Samus icon and the menu title **Metroid Zero
Mission / DS**. Copy `ZeroMission.nds` to the flashcart SD root. First launch
extracts the ROM, BIOS and configuration; subsequent launches verify and reuse
them. Keep about 9 MiB free beyond the NDS file. Preserve the separate save:

```text
_zeromission/5de8536afe1f0078ee6fe1089f890e8c7aa0a6e8/rom.sav
```

Replacing the NDS does not replace this save. Shared lid sleep pauses guest
execution and audio and flushes pending save data before entering hardware
sleep. Sleep becomes available after extraction and runtime startup.

## Adapter and memory layout

`runtime/zeromission/` implements the existing GBARunner3 display hook interface.
The `FusionScreen` filenames/function names are that shared interface; the
Zero Mission renderer and ROM offsets are independent of Fusion's adapter.
The renderer only reads game state. No ROM artwork is checked into the repo;
it is loaded from the user's ROM during startup.

Addresses are based on the US ROM and the pinned
[metroidret/mzm reference](https://github.com/metroidret/mzm/tree/10f3d97ac0fdb5929c710123fda1155337de8047).
The reference's MIT notice is retained in `licenses/metroidret-mzm-mit.txt`.

| Data | Address / offset |
| --- | --- |
| Current area / room | `0x03000054` / `0x03000055` |
| Current map cell X / Y | `0x03000059` / `0x0300005A` |
| Clipdata width / height | `0x030000B8` / `0x030000BA` |
| Room origin X / Y | `0x030000CA` / `0x030000CB` |
| Loaded area | `0x03000BF1` |
| Main / sub game mode | `0x03000C70` / `0x03000C72`; live = 4 / 2 |
| Demo state | `0x030013D2`; live = 0 |
| Explored / raw tilemaps | `0x02034000` / `0x02034800`, each 32×32 halfwords |
| Map tiles | ROM `0x40E0C4`, `0x3000` bytes |
| English area-link tiles | ROM `0x4110C4`, bounded LZ stream to `0x400` bytes |
| Five palette banks | ROM `0x411360`, 160 bytes |

Map tile updates are limited to every eighth frame and skipped when the room,
position and current tile are unchanged. A bounded flood fill follows interior
pixels in the native artwork, within the room's bounds, to avoid highlighting
neighboring rooms with overlapping bounding boxes. Rendering services the
shared audio refill checkpoints. The DS performs the actual tile rendering.

Zero Mission uses the first eight JIT patch addresses from upstream's
`configs/BMXE00.json` for the main game's interrupt/audio paths. The later
addresses belong to the bonus NES emulator and are not enabled here. Read-only
runtime data is moved out of the crowded executable VRAM region with the same
memory-layout patch used by Emerald. Emerald's game-specific HBlank, high-code
and sleep changes are not applied.

## Emulator and validation

Rebuild the current patched melonDS core and optional desktop app:

```sh
.venv/bin/python tools/build_patched_emulator.py
.venv/bin/python tools/build_melonds_gui.py
.venv/bin/python tools/test_zeromission.py \
  --package artifacts/zeromission/ZeroMission.nds \
  --output artifacts/zeromission-validation
```

The previous patched core stalled before the title screen. GBARunner3 pulses
the GX FIFO interrupt condition when another guest interrupt is pending;
melonDS cleared the pending IF flag when that condition was disabled. The
updated patch preserves the latched request until acknowledgement. This is
consistent with the ordering described in
[GBATEK's GXSTAT/IF notes](https://mgba-emu.github.io/gbatek/#ds3dstatus).
It is an emulator correction, not a game ROM patch.

Local acceptance covers:

- First-run extraction and exact hashes of all three payloads.
- Ordinary title/file-menu/new-game progression; blank bottom screen during intro.
- Live Brinstar gameplay and movement after sleep.
- Real lid input during intro and gameplay; hardware sleep state, frozen guest
  RAM, muted audio, preserved save buffer and successful wake.
- Real native room loads in all seven areas through **test-only** area/door
  warps, with independently specified room-cell fixtures and exact pixel
  comparisons against the ROM tiles and live guest tilemap.
- Centered top-screen gameplay, map labels, current-room and Samus highlights.
- Second launch reusing all payloads and preserving the primary save slots.
  Retail Zero Mission initializes a backup copy and option records on this
  first reboot. A third launch preserves the initialized save byte-for-byte.

The accepted package SHA-256 is
`7e2b4ff14d5b19fcdc592c41819b09f521abdabfe414a5a950e9c821c771bb6d`;
the runtime template is
`a549b2d8f528e3a4414326301ba13c5ff722a9b39848455a09a7605fe65d8e97`.
Local detailed evidence (69 assertions) is in
`artifacts/zeromission-acceptance-v3/result.json`. A clean rebuild reproduced the
same template bytes. The existing Fusion, Zelda and Emerald templates remain
byte-identical to v0.4.0; their tests also passed with the updated emulator
(Fusion/Zelda lid-sleep suites and Emerald random-battle transition after sleep).
These tests do not establish full-game completion, every boss/effect, audio
quality on real hardware or console sleep reliability. Test the supplied NDS
on DS Lite/DSpico before publishing hardware compatibility claims.
