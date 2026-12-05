# Castlevania GBA adapters

Version 0.5.0 adds Circle of the Moon, Harmony of Dissonance, and Aria
of Sorrow.
They use the same packager, first-launch extractor, separate saves, and lid sleep
as the other games. Harmony and Aria use proportional DSi-mode top-screen
scaling. Circle always keeps the original centered 240×160 view.

| CLI game | Input | SHA-1 | Output |
| --- | --- | --- | --- |
| `cotm` | Circle of the Moon, USA revision 0, 8 MiB | `d661b01eb94186435723ac03344792c11c20c522` | `CircleMoon.nds` |
| `hod` | Harmony of Dissonance, USA revision 0, 8 MiB | `b90da0d9be0b3a0893cd9e2c399056bcf9579e21` | `Harmony.nds` |
| `aos` | Aria of Sorrow, USA revision 0, 8 MiB | `abd71fe01ebb201bcc133074db1dd8c5253776c7` | `Aria.nds` |

The lower screen shows an enlarged, scrolling view of the explored castle.
Gold identifies the current room; white identifies the player's map cell.
Save rooms are red; warp rooms use distinct colors. Castle geometry comes
from the user's ROM. Edges are redrawn as DS tiles at twice the native map-cell
size. Secret walls remain solid. This is a read-only map: touching it does not
warp the player, equip an item, or change the game. The lower screen stays
blank before a valid player/map state is available.

Harmony selects the active castle's exploration flags, so exploring Castle A
does not reveal Castle B. Aria uses the native castle-map bounds; the
Chaotic Realm's off-map rooms do not acquire an invented exploration map.
The adapters do not add inventory, soul, spell-book, or DSS touch controls.

Keep `_cotm`, `_hod`, and `_aos` when replacing NDS files. Each contains
`<actual ROM SHA-1>/rom.sav` and a `v1` payload directory. The packager's usual
`--allow-unsupported-rom --game <key>` option applies, with conservative code
and table checks. Passing those checks is not a guarantee that a hack works.

## Implementation

`runtime/castlevania/CastlevaniaScreen.inc` is an original shared renderer.
The small `runtime/cotm`, `runtime/hod`, and `runtime/aos` overlays select a
compile-time reader. Data is loaded through FatFs at startup. The VBlank path
never reads the SD card, allocates memory, accesses a paged GBA ROM pointer,
or writes game RAM. It checks state every eight frames and only redraws when
position or exploration changes. Tilemap writes are halfword-sized; audio is
serviced during map work. Native DS and enlarged DSi paths share the existing
top-screen copy and sleep implementation. The bundled Aria/Harmony configuration
also retains the pinned upstream `A2CE00.json`/`ACHE00.json` ARM JIT patch
addresses. Packaging passes an explicit configuration, so relying on an
external `_gba/configs` directory would silently lose those game-specific fixes.

Verified US revision-0 layout:

| Game | ROM map data | Live state |
| --- | --- | --- |
| Circle | `0xD9B3C`: 64×42 bytes, fill class and right/bottom edges; `0x66EB08`: 15 room-origin table pointers | `0x020253FC/FD`: area/room; `0x02025428`: exploration, eight bytes per row; `0x02027770`: Nathan actor pointer; movement pointer at actor + `0x6C`, 16.16 X/Y at movement + 4/+8 |
| Harmony | `0xDAD94`: 64×40 halfwords; `0xDC194`: packed left/top edges | `0x02000070`: packed castle and room-map origin; `0x02000462/466`: player screen X/Y; `0x0200A446/A44A`: camera X/Y; explored words start at `0x0200008C` (A) and `0x02000090` (B) |
| Aria | `0x116650`: map halfwords; `0x117DD0`: packed left/top edges; native castle view uses rows 0–34 | `0x0200008C`: packed room-map origin; `0x02000526/52A`: player screen X/Y; `0x0200A09A/A09E`: camera X/Y; visited words start at `0x020000B8` |

Aria and Harmony use 256×256 world-pixel map cells. Their exploration words
are arranged in two 32-column halves: row offset `y*8`, with another `320`
bytes for columns 32–63. The bit is `x & 31`. Treating these as an ordinary
row-major bitmap falsely reveals rooms on the other side of the castle.
Circle's movement block is pointer-checked before use; its map cells are
also 256 world pixels wide/high.

Format research used [DSVEdit](https://github.com/LagoLunatic/DSVEdit), pinned
at `d252b04237a1d40c1168f2d487685b6ea08fd73f`, particularly its AoS/HoD RAM
notes and map metadata definitions, and the
[Circle randomizer's research notes](https://github.com/calm-palm/cotm-randomizer),
pinned at `8cc20897f4b1e08b6c7e7f016cc4216acafdf8e8`. Addresses and indexing were
checked against the locally supplied ROMs and live emulator memory. No game
code, ROM bytes, castle artwork, or generated disassembly is committed.
Reference notices are retained under `licenses/`.

## Build and test

Build each template with the pinned toolchain, then use the normal CLI:

```sh
.venv/bin/python tools/build_dual_screen.py --game cotm --package-template
.venv/bin/python tools/build_dual_screen.py --game hod --package-template
.venv/bin/python tools/build_dual_screen.py --game aos --package-template
.venv/bin/python tools/fusion_pack.py "Castlevania - Aria of Sorrow (USA).gba" --bios gba_bios.zip -o artifacts/Aria.nds
.venv/bin/python tools/test_castlevania.py --game aos --package artifacts/Aria.nds --output artifacts/aos-test
```

For Harmony and Aria, repeat the test with `--enlarged` to exercise the DSi scaling branch in DS-mode
melonDS. This does not emulate a 3DS or establish physical-console performance.
The harness uses the project's patched melonDS core, real game inputs and real
lid input. It checks startup blanking, live position markers, exploration,
intro/gameplay sleep, frozen guest memory and silent audio while asleep,
resume, first extraction, second-launch reuse, and save-file preservation.
Circle also samples jumps and attacks: Nathan’s animation state must not hide
the map. `tools/test_castlevania_maps.py` separately seeds exploration flags
in isolated emulator RAM and compares each displayed cell with native ROM
metadata. Its Harmony fixture fully reveals A while leaving only one B cell
visited; it does not claim to have played through to Castle B.
Generated reports and screenshots stay in ignored `artifacts/` directories.

The initial three-game acceptance run passed 2,625 emulator assertions across
native-size, enlarged, and map-probe tests. Clean runtime rebuilds reproduced
all three tested NDS packages byte for byte. The existing four games' runtime
templates remained unchanged. Local Mac and Windows packager builds include
all seven profiles; Windows cross-builds record Git provenance from the host
because the isolated Wine environment does not contain Windows Git.

These are opening-area tests, not full playthroughs. Broader DS Lite/3DS testing,
late-game areas, alternate characters/modes, and subjective audio quality
remain hardware/playthrough checks. Do not treat a successful boot as complete
game compatibility.

### Circle of the Moon uses native size

On December 4, 2026, the user reported vertical scrolling tearing on a 3DS
with the enlarged view, then confirmed that the native-size build looked good
on both DS Lite and 3DS. Normal Circle builds now disable enlargement and use
the existing centered 240×160 copy on every console. ROM, BIOS, configuration
and save paths are unchanged. The native-size package passed 143 emulator
assertions, including gameplay, maps, sleep, audio and second-launch save reuse.
This is a display-specific hardware confirmation, not a full playthrough.

The optional `--native-display` build flag still creates a separate comparison
runtime with a `-native-display` suffix for any game. Test such a build with
`tools/test_castlevania.py --runtime-dir <runtime directory>` to use its matching
debug symbols. The harness rejects `--enlarged` for native-size runtimes.
