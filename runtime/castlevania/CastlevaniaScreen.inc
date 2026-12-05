// Original read-only map adapter. Format references and verified addresses:
// docs/castlevania.md. All castle data is read from the user's ROM at startup.
#include "common.h"
#include <libtwl/mem/memVram.h>
#include <libtwl/gfx/gfx.h>
#include <libtwl/gfx/gfxBackground.h>
#include <libtwl/sys/sysPower.h>
#include "SystemIpc.h"
#include "FusionScreen.h"
#include "DisplayAudio.h"
#include "Fat/ff.h"
extern FIL gFile;
#define CV_RAM [[gnu::section(".ewram.bss")]]
extern "C" {
CV_RAM u32 gFusionScreenActive;
// ready, live, map x/y, castle, viewport x/y, drawn cells, refreshes.
CV_RAM u32 gCastlevaniaMapDebug[9];
}
static constexpr unsigned Height = CV_GAME == 0 ? 42 : CV_GAME == 2 ? 35 : 40;
static constexpr unsigned Cells = 64 * Height;
CV_RAM static u16 sMetadata[Cells], sQueue[Cells];
CV_RAM static u8 sLines[(Cells + 1) / 2], sRoom[Cells];
CV_RAM static u16 sOrigins[15][32];
CV_RAM static u8 sRoomCounts[15];
CV_RAM static u32 sTicks, sLastSignature;
CV_RAM static bool sWasLive;
CV_RAM static bool sReady;
static volatile u16* const sMap = (volatile u16*)0x06206800;
static volatile u16* const sWorld = (volatile u16*)0x06206000;
#include "CastlevaniaFont.inc"
static unsigned readByte(u32 address) { return *(volatile const u8*)address; }
static unsigned half(u32 address) { return *(volatile const u16*)address; }
static int signedHalf(u32 address) { return *(volatile const s16*)address; }
static unsigned word(u32 address) { return *(volatile const u32*)address; }
static bool readRom(u32 offset, void* out, unsigned size)
{
    UINT n = 0;
    return offset <= 0x800000 && size <= 0x800000 - offset &&
        f_lseek(&gFile, offset) == FR_OK && f_read(&gFile, out, size, &n) == FR_OK && n == size;
}
static unsigned line(unsigned at)
{
#if CV_GAME == 0
    return sMetadata[at] & 15; // right and bottom, unlike Aria/Harmony
#else
    return (sLines[at / 2] >> ((at & 1) ? 0 : 4)) & 15;
#endif
}
// Unified directions: left, top, right, bottom. 1 secret, 2 door, 3 wall.
static unsigned edge(unsigned at, unsigned direction)
{
    unsigned x = at & 63, y = at >> 6;
#if CV_GAME == 0
    if (direction == 0) { if (!x) return 3; --at; }
    if (direction == 1) { if (!y) return 3; at -= 64; }
    unsigned e = (line(at) >> ((direction & 1) ? 0 : 2)) & 3;
    return e == 1 ? 3 : e == 3 ? 1 : e;
#else
    if (direction == 2) { if (x == 63) return 3; ++at; }
    if (direction == 3) { if (y == Height - 1) return 3; at += 64; }
    return (line(at) >> ((direction & 1) ? 2 : 0)) & 3;
#endif
}
static bool occupied(unsigned at)
{
#if CV_GAME == 0
    return (sMetadata[at] >> 4) != 0;
#else
    return sMetadata[at] != 0xFFFF;
#endif
}
static bool visited(unsigned at, unsigned castle)
{
    unsigned x = at & 63, y = at >> 6;
#if CV_GAME == 0
    return (word(0x02025428 + y * 8 + (x >> 5) * 4) >> (x & 31)) & 1;
#else
    // Native maps store 32-column halves in separate blocks, with two words
    // per row. Aria's second word is visited; Harmony's words are castles A/B.
    unsigned base = CV_GAME == 2 ? 0x020000B8 : 0x0200008C + castle * 4;
    return (word(base + y * 8 + (x >> 5) * 320) >> (x & 31)) & 1;
#endif
}
static void roomMask(unsigned current, unsigned castle)
{
    for (unsigned i = 0; i < Cells; ++i) sRoom[i] = 0;
    unsigned head = 0, tail = 1;
    sRoom[current] = 1; sQueue[0] = current;
    while (head < tail)
    {
        if ((head & 7) == 0) displayServiceAudio();
        unsigned at = sQueue[head++];
        for (unsigned d = 0; d < 4; ++d)
        {
            if (edge(at, d)) continue;
            int next = int(at) + (d == 0 ? -1 : d == 1 ? -64 : d == 2 ? 1 : 64);
            if (next < 0 || unsigned(next) >= Cells || sRoom[next] ||
                !occupied(next) || !visited(next, castle)) continue;
            sRoom[next] = 1; sQueue[tail++] = next;
        }
    }
}
static unsigned style(unsigned at, unsigned castle)
{
    unsigned data = sMetadata[at];
#if CV_GAME == 0
    // Native fill classes: ordinary, save, warp, and arena/special rooms.
    unsigned type = data >> 4;
    return type == 2 ? 1 : type == 3 ? 2 : 0;
#else
    if (data & 0x8000) return 1;
    if (CV_GAME == 2) return data & 0x4000 ? 2 : 0;
    if ((castle == 0 && (data & 0x4000)) || (castle == 1 && (data & 0x2000)))
        return castle ? 4 : 3;
    return 0;
#endif
}
static bool position(unsigned& x, unsigned& y, unsigned& castle)
{
    castle = 0;
#if CV_GAME == 0
    unsigned area = readByte(0x020253FC), room = readByte(0x020253FD);
    if (area >= 15 || room >= sRoomCounts[area]) return false;
    unsigned origin = sOrigins[area][room];
    // The native actor list identifies Nathan; its movement block holds 16.16
    // coordinates. Validate both pointers before reading during room changes.
    unsigned actor = word(0x02027770);
    if ((actor & 3) || actor < 0x02000000 || actor > 0x0203FF90 ||
        word(actor) != 0x0B || word(actor + 0x14) != 0x0866EB74) return false;
    unsigned movement = word(actor + 0x6C);
    // The actor state byte changes for jumps, crouches and attacks. It is
    // not a loaded-game flag; the actor identity and movement block are.
    if ((movement & 3) ||
        movement < 0x02000000 || movement > 0x0203FFF4) return false;
    int wx = (s32)word(movement + 4), wy = (s32)word(movement + 8);
    if (wx < 0 || wy < 0) return false;
    x = (origin & 255) + (unsigned(wx) >> 24);
    y = (origin >> 8) + (unsigned(wy) >> 24);
#else
    if (readByte(CV_GAME == 2 ? 0x02000010 : 0x0200000C) != (CV_GAME == 2 ? 4u : 3u)) return false;
    unsigned packed = half(CV_GAME == 2 ? 0x0200008C : 0x02000070);
    unsigned room = word(CV_GAME == 2 ? 0x02000088 : 0x02000068);
    if (room < 0x08000000 || room > 0x087FFFDC) return false;
    unsigned player = CV_GAME == 2 ? 0x02000526 : 0x02000462;
    unsigned camera = CV_GAME == 2 ? 0x0200A09A : 0x0200A446;
    int wx = signedHalf(player) + signedHalf(camera);
    int wy = signedHalf(player + 4) + signedHalf(camera + 4);
    if (wx < 0 || wy < 0) return false;
    x = (CV_GAME == 2 ? packed & 127 : (packed >> 1) & 63) + (unsigned(wx) >> 8);
    y = (CV_GAME == 2 ? (packed >> 7) & 127 : (packed >> 8) & 63) + (unsigned(wy) >> 8);
    if (CV_GAME == 1) castle = packed & 1;
#endif
    return x < 64 && y < Height && occupied(y * 64 + x) && visited(y * 64 + x, castle);
}
[[gnu::noinline]] static void updateMap()
{
    unsigned x = 0, y = 0, castle = 0;
    bool live = sReady && position(x, y, castle);
    gCastlevaniaMapDebug[1] = live;
    if (!live) { REG_DISPCNT_SUB = 0x10000; sWasLive = false; return; }
    u32 signature = (y * 64 + x) | (castle << 16);
    unsigned base = CV_GAME == 0 ? 0x02025428 : CV_GAME == 1 ? 0x0200008C : 0x020000B4;
    unsigned length = CV_GAME == 0 ? 336 : 640;
    for (unsigned i = 0; i < length; i += 4) signature = signature * 16777619u ^ word(base + i);
    if (sWasLive && signature == sLastSignature) return;
    sLastSignature = signature; sWasLive = true;
    unsigned current = y * 64 + x;
    roomMask(current, castle);
    unsigned left = x > 15 ? x - 15 : 0, top = y > 9 ? y - 9 : 0;
    if (left > 32) left = 32;
    if (top > Height - 20) top = Height - 20;
    unsigned drawn = 0;
    for (unsigned i = 0; i < 640; ++i)
    {
        if ((i & 31) == 0) displayServiceAudio();
        unsigned at = (top + (i >> 5)) * 64 + left + (i & 31), tile = 256;
        if (occupied(at) && visited(at, castle))
        {
            tile = 0;
            for (unsigned d = 0; d < 4; ++d) tile |= edge(at, d) << (d * 2);
            unsigned palette = at == current ? 6 : sRoom[at] ? 5 : style(at, castle);
            tile |= palette << 12; ++drawn;
        }
        if (sWorld[96 + i] != tile) sWorld[96 + i] = tile;
    }
    if (CV_GAME == 1) text(23, 0, castle ? "CASTLE B" : "CASTLE A");
    REG_DISPCNT_SUB = 0x10300;
    gCastlevaniaMapDebug[2] = x; gCastlevaniaMapDebug[3] = y;
    gCastlevaniaMapDebug[4] = castle; gCastlevaniaMapDebug[5] = left;
    gCastlevaniaMapDebug[6] = top; gCastlevaniaMapDebug[7] = drawn;
    ++gCastlevaniaMapDebug[8];
}
bool fusionScreenSupports(const GbaHeader& h)
{
    return h.gameCode == GAMECODE(CV_CODE) && h.softwareVersion == 0;
}
void fusionScreenInitialize()
{
    displayAudioInitialize(); sys_setMainEngineToTopScreen(); sys_set2DGraphicsSubPower(true);
    sysipc_setTopBacklight(true); sysipc_setBottomBacklight(true); REG_DISPCAPCNT = 0;
    mem_setVramCMapping(MEM_VRAM_C_LCDC); mem_setVramDMapping(MEM_VRAM_D_LCDC);
    mem_setVramHMapping(MEM_VRAM_H_SUB_BG_00000);
    auto frame = (volatile u32*)0x06840000;
    for (unsigned i = 0; i < 0x40000 / 4; ++i) frame[i] = 0;
    auto vram = (volatile u32*)0x06200000;
    for (unsigned i = 0; i < 0x7000 / 4; ++i) vram[i] = 0;
    REG_DISPCNT_SUB = 0x10000; REG_MASTER_BRIGHT_SUB = 0; REG_BLDCNT_SUB = 0;
    REG_BG0CNT_SUB = (1 << 2) | (13 << 8);
    REG_BG1CNT_SUB = 1 | (12 << 8);
    REG_BG0HOFS_SUB = REG_BG0VOFS_SUB = REG_BG1HOFS_SUB = REG_BG1VOFS_SUB = 0;
    for (unsigned i = 0; i < 1024; ++i) sWorld[i] = 256;
    auto font = (volatile u32*)0x06204000;
    for (const auto& glyph : sGlyphs)
        for (unsigned y = 0; y < 7; ++y)
        {
            u32 row = 0;
            for (unsigned x = 0; x < 5; ++x)
                if (glyph.rows[y] & (16 >> x)) row |= 1u << ((x + 1) * 4);
            font[unsigned(glyph.character) * 8 + y] = row;
        }
    // 256 edge combinations, palette banks supply native room classes.
    // Secret walls are drawn solid so the companion doesn't reveal secrets.
    for (unsigned tile = 0; tile < 256; ++tile)
        for (unsigned y = 0; y < 8; ++y)
        {
            u32 row = 0;
            for (unsigned x = 0; x < 8; ++x)
            {
                unsigned ink = 1;
                for (unsigned d = 0; d < 4; ++d)
                {
                    unsigned e = (tile >> (d * 2)) & 3;
                    bool boundary = d == 0 ? x == 0 : d == 1 ? y == 0 : d == 2 ? x == 7 : y == 7;
                    unsigned along = (d & 1) ? x : y;
                    if (e && boundary) ink = e == 2 && along >= 3 && along <= 4 ? 3 : 2;
                }
                row |= ink << (x * 4);
            }
            vram[tile * 8 + y] = row;
        }
    const u16 fills[] = {u16(28 << 10), 31, u16(31 | 31 << 5), u16(31 | 16 << 5),
                         u16(24 << 5), u16(31 | 22 << 5 | 6 << 10), 0x7FFF};
    auto palette = (volatile u16*)0x05000400;
    for (unsigned i = 0; i < 7; ++i)
    {
        palette[i * 16] = 0; palette[i * 16 + 1] = fills[i];
        palette[i * 16 + 2] = 0x7FFF; palette[i * 16 + 3] = (25 << 5) | (25 << 10);
    }
    palette[241] = 0x7FFF;
    text(0, 0, CV_GAME == 0 ? "CIRCLE OF THE MOON" : CV_GAME == 1 ? "HARMONY OF DISSONANCE" : "ARIA OF SORROW");
    text(0, 1, "EXPLORED MAP    WHITE - YOU");
#if CV_GAME == 0
    // Use the scratch queue for 8-bit ROM data; VRAM must only see 16/32-bit stores.
    sReady = readRom(0xD9B3C, sQueue, Cells);
    for (unsigned i = 0; i < Cells; ++i) sMetadata[i] = ((u8*)sQueue)[i];
    u32 pointers[15];
    sReady = sReady && readRom(0x66EB08, pointers, sizeof(pointers));
    for (unsigned i = 0; sReady && i < 15; ++i)
    {
        unsigned end = i == 14 ? 0x080DBDDE : pointers[i + 1];
        unsigned count = (end - pointers[i]) / 2;
        if (count > 32 || pointers[i] < 0x08000000 || pointers[i] >= 0x08800000) { sReady = false; break; }
        sRoomCounts[i] = count;
        sReady = readRom(pointers[i] - 0x08000000, sOrigins[i], count * 2);
    }
#else
    sReady = readRom(CV_GAME == 2 ? 0x116650 : 0xDAD94, sMetadata, sizeof(sMetadata)) &&
        readRom(CV_GAME == 2 ? 0x117DD0 : 0xDC194, sLines, sizeof(sLines));
#endif
    gCastlevaniaMapDebug[0] = sReady;
    gFusionScreenActive = 1;
}
extern "C" [[gnu::section(".itcm")]] void fusionScreenVBlank()
{
    if (gDisplayScaleMode) displayCopyEnlarged();
    else
    {
        // Crop the captured 256px stride to the GBA's 240x160 image. C's black
        // 8px/16px borders are initialized once and are never overwritten.
        // ARM block transfers avoid DMA channels owned by guest emulation.
        const void* src = (const void*)0x06860000;
        void* dst = (void*)(0x06840000 + (16 * 256 + 8) * 2);
        asm volatile(
            "mov r2, #160\n"
            "1: mov r3, #15\n"
            "2: ldmia %0!, {r4-r11}\n"
            "stmia %1!, {r4-r11}\n"
            "subs r3, r3, #1\n"
            "bne 2b\n"
            "add %0, %0, #32\n"
            "add %1, %1, #32\n"
            "subs r2, r2, #1\n"
            "tst r2, #15\n"
            "bne 1b\n"
            "push {r0-r3,r12,lr}\n"
            "bl displayServiceAudio\n"
            "pop {r0-r3,r12,lr}\n"
            "cmp r2, #0\n"
            "bne 1b\n"
            : "+r"(src), "+r"(dst) : : "r2", "r3", "r4", "r5", "r6", "r7",
              "r8", "r9", "r10", "r11", "lr", "cc", "memory");
    }
    REG_DISPCAPCNT = 0x80330000; // engine A -> D, 256x192, every frame
    if ((++sTicks & 7) == 0) updateMap();
}
