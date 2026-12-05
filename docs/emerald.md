# Pokemon Emerald adapter

Targets the original English USA/Europe Emerald ROM (`BPEE`, revision 0,
16 MiB, SHA-1 `f3ae088181bf583e55daf962a92bb46f4f1d07b7`). The packager
recognizes it automatically and creates `Emerald.nds`, with an original
code-drawn green gem icon and `Pokemon Emerald / DS` launcher title.

## Bottom screen

The basic Hoenn region map uses the game's own 8bpp tiles, palette, tilemap,
location names, and Brendan/May map icons, read from the user's ROM at startup.
The template and repository contain none of that artwork. The 240×160 map is
centered on the bottom screen, with a location label and trainer marker. No
map navigation, touch actions, local-town maps or dungeon floor plans are added.
The bottom screen stays blank through the intro/title and until a valid Hoenn
location is available. Menus and battles retain the last overworld location.

Outdoor coordinates are scaled to the current region's map cells. Interiors
retain the last outside cell for the same section, or use the section's first
cell when starting there. This is a basic region tracker: special ferry,
dynamic cave, and secret-base positioning is not yet a full replacement for
all of the game's PokeNav location rules. Invalid/unknown locations do not
trigger reads through untrusted guest pointers.

Map assets and map-layout dimensions are cached before guest execution. VBlank
updates are read-only and throttled; no SD reads, decompression, guest ROM
paging, or allocations happen there. DS tile backgrounds draw the map, text,
and marker separately, so moving the marker does not redraw the full screen.
The top screen uses the shared capture path: centered 240×160 in DS mode,
or proportion-preserving 256×171 in DSi mode (including 3DS/DSpico).

## Packaging and testing

```sh
.venv/bin/python tools/build_dual_screen.py --game emerald --package-template
.venv/bin/python tools/gba_ds_pack.py "Pokemon - Emerald Version (USA, Europe).gba" \
  --bios gba_bios.zip -o artifacts/emerald/Emerald.nds --manifest
.venv/bin/python tools/gba_ds_pack.py --inspect artifacts/emerald/Emerald.nds
```

First launch extracts the 16 MiB game and BIOS; allow another 17 MiB free beyond
the NDS file. Saves use `_emerald/<ROM SHA-1>/rom.sav`. Keep that directory when
replacing the NDS. Emerald inherits the shared lid-sleep implementation:
finish pending storage work, suspend, then restore gameplay and audio on wake.
DS Lite gameplay and in-game sleep have been reported working. The revised intro
sleep handoff and 3DS/DSpico acceptance still need physical testing.

## Reference data

Addresses and structures were checked against
[pret/pokeemerald](https://github.com/pret/pokeemerald/tree/18a8c35919243a267d59263fabfcc201a143e3f6),
its `symbols` branch, `src/region_map.c`, `include/global.h`,
`include/global.fieldmap.h`, and `include/main.h`.

| Data | US ROM or guest RAM address |
| --- | --- |
| Map palette | `0x0859F73C` |
| Compressed 233-tile 8bpp map art | `0x0859F77C` |
| Compressed 64×64 affine tilemap | `0x085A04E0` |
| Brendan / May icon palettes and tiles | `0x085A082C` / `0x085A08CC` |
| 213 region entries and names | `0x085A147C` |
| 441 layout pointers | `0x08481DD4` |
| Current map header | `0x02037318` |
| Main callbacks | `0x030022C0` |
| SaveBlock1 / SaveBlock2 pointers | `0x03005D8C` / `0x03005D90` |

The Emerald-only memory patch moves startup constants out of executable VRAM
and uses a 16-bit SCFG mode read. Emerald also requires the upstream
[cache-hicode implementation](https://github.com/Gericom/GBARunner3/tree/ef80000aba387ff05e3b2f6d5481b8816bf5d2a4):
its boot and flash-save routines extend beyond the baseline's 2 MiB executable
ROM window. `gbarunner3-emerald-hicode.patch` ports that branch's ARM9 changes
onto the pinned runtime, after the shared package and sleep patches. Fusion
and Zelda do not use this patch.

The new MPU setup allows privileged startup code in main RAM; the map loader
uses it to free executable VRAM. Temporary map buffers are released before
loading layout pointers, and all allocations are checked. The 2 KiB cache
sentinel buffer is aligned in main RAM and explicitly flushed before instruction
cache prefetches. Cache-maintenance code remains in ITCM,
with its C implementation optimized for size and existing fixed-layout gaps
used for small handlers. The runtime still fits the original DS memory budget.

Emerald also needs explicit startup JIT patch addresses. Its packaged
`config.json` includes the eight addresses from
[GBARunner3's BPEE00 configuration](https://github.com/Gericom/GBARunner3/blob/ef80000aba387ff05e3b2f6d5481b8816bf5d2a4/configs/BPEE00.json).
The extractor validates this game-specific config's size and hash, so no external
`_gba/configs` folder is required. Fusion and Zelda keep their existing config
bytes and save paths.

## Emulator support and acceptance

The patched interpreter additionally models explicit ARM946E-S instruction-cache
prefetch, lockdown and debug tag/data access. Ordinary uncached/fast-memory code
keeps melonDS's existing timing approximation; this is not a cycle-accurate cache
model. MPU changes rebuild only the affected address ranges. Fetch faults travel
with the instruction pipeline, including sequential page crossings, and a Thumb
`POP {pc}` commits its stack writeback before a destination prefetch abort.
These operations follow the
[ARM946E-S technical reference](https://documentation-service.arm.com/static/5e8e3ee588295d1e18d3aa82).
The cache/pipeline state is included in a separate emulator save-state section.

Original, ROM-free diagnostics in `tests/nds_icache_probe/` exercise cache fills,
retagging, execution from cache, cache-only writes, invalidation, POP writeback,
and sequential prefetch faults. Run them with the existing abort diagnostics:

```sh
.venv/bin/python tools/build_probes.py
.venv/bin/python tools/test_cpu_probes.py --output artifacts/cpu-checks
.venv/bin/python tools/test_emerald.py \
  --package artifacts/emerald/Emerald.nds --output artifacts/emerald-checks
.venv/bin/python tools/test_emerald_intro_sleep.py \
  --package artifacts/emerald/Emerald.nds --output artifacts/emerald-intro-checks
```

The Emerald acceptance suite starts a new game using real inputs, compares the
bottom map and trainer against independently decoded ROM artwork, closes and
opens the emulated lid repeatedly, checks frozen guest memory and silent audio,
and exercises an in-game save followed by a second launch. It creates isolated
SD-card directories and never overwrites the user's existing save.

The intro suite closes the lid twice during Birch's introduction, then advances
his dialogue after waking. It checks guest VBlank progress, frozen memory and
silent audio during sleep, resumed music, stack guards, and an untouched blank
save. A DS Lite report found an intro-only freeze in the initial Emerald build;
the emulator did not reproduce that hardware failure. Emerald's sleep handoff
now drains cartridge work before acknowledging sleep and never services audio
DMA after that acknowledgement. ARM7 also refuses to sleep while its filesystem
transaction counter is outstanding. Physical confirmation of this fix remains
necessary; the earlier in-game sleep test alone did not cover the intro. The
change lives in `patches/gbarunner3-emerald-sleep.patch`; the other games retain
their previously tested sleep implementations.

Acceptance covers early single-player play, not a complete playthrough or
multiplayer/link features. Physical DS Lite gameplay has been reported working;
the revised intro sleep handoff still needs testing on the console.

### Battle regression and hardware investigation

A DS Lite report describes scrambled graphics, a freeze and corrupted audio
during the first random encounter's transition, before Pokemon appear. A repeat
after a fresh boot without closing the lid rules out sleep as a prerequisite.
The opening Zigzagoon fight works. On 2026-12-01, the maintainer confirmed
that the transition fix also resolves the random-encounter crash on DS Lite
with DSpico. This is confirmation of the reported encounter, not a complete
playthrough or a full hardware compatibility matrix.
The patched emulator completes a Route 101 battle both with and without prior
sleep, including a random encounter triggered by walking after waking;
emulator success does not establish that the console bug is fixed.

The fix in `gbarunner3-emerald-battle-hblank.patch` handles BPEE0's
`HBlankCB_Slice` directly in the host interrupt, copying the game's active
scanline offsets to BG1/2/3 and preserving the guest interrupt-check flags.
The blur transition used in the opening fight does not use this callback.
The original transition task, scanline tables, window DMA and combat logic
remain intact. Other callbacks retain the VM interrupt path. This targets
scanline interrupt overhead as a suspected cause, not a confirmed diagnosis.

The hook runs from ITCM; three startup/dynamic-JIT helpers move to main RAM to
fit it. Emerald's configuration disables dynamic JIT after its startup patches.
Two DTCM counters record handled scanlines and writes crossing a scanline
boundary. Add `--native-hblank` to the battle regression to require that the
hook is used during the transition and stops afterward, and to record timing.
The emulator still reports occasional boundary crossings (1–4 out of more than
6,000 handled lines in the tested runs); the hook does not guarantee a hard
scanline deadline. An initial zero-crossing assertion was too strong for this
software IRQ path and is retained as diagnostic telemetry instead. Functional
acceptance checks battle completion, guest progress, maps and sleep separately.
These counters do not measure physical DS Lite timing.

`tools/test_emerald_battle.py` uses the isolated early-game save produced by
`test_emerald.py`. Pass its `first/state/save/melonDS DS/dldi_sd_card/_emerald/`
`<ROM SHA-1>/rom.sav` as `--seed-save`. The test rejects other saves and copies
the fixture into a new SD directory. Run once without `--sleep` and once with it:

```sh
.venv/bin/python tools/test_emerald_battle.py \
  --package artifacts/emerald/Emerald.nds \
  --seed-save "artifacts/emerald-checks/first/state/save/melonDS DS/dldi_sd_card/_emerald/f3ae088181bf583e55daf962a92bb46f4f1d07b7/rom.sav" \
  --output artifacts/emerald-battle-checks
# Repeat with --sleep and a different --output directory.
# Add --walk --sleep to trigger the encounter by walking after waking.
```

The fixture invokes native starter selection, then uses test-only RAM scripts
to warp to Route 101. By default a script starts a level-2 Poochyena battle;
`--walk` instead sends movement inputs through the grass, leaving encounter
selection to the game. Original game code creates the party and runs
transitions, attacks and the return to the field.
Checks cover damage, victory, continued guest execution, bottom-map location,
stack guards and audio activity. The sleep variant also checks that guest RAM
stops changing while the lid is closed. These tests do not certify audio quality
or model DSpico storage timing.
No fixture scripts are included in packaged games.
