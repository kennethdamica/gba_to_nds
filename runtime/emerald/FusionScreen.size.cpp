#include "common.h"
#include <libtwl/mem/memVram.h>
#include <libtwl/gfx/gfx.h>
#include <libtwl/gfx/gfxBackground.h>
#include <libtwl/sys/sysPower.h>
#include "SystemIpc.h"
#include "FusionScreen.h"
#include "DisplayAudio.h"
#include "cp15.h"
#include "Fat/ff.h"
#include <memory>

extern FIL gFile;
extern "C" {
[[gnu::section(".ewram.bss")]] u32 gFusionScreenActive;
// Read-only diagnostics for emulator acceptance: visible, section, map x/y.
[[gnu::section(".ewram.bss"), gnu::aligned(32)]] volatile u32 gEmeraldMapState[8];
}
struct Region { u8 x, y, w, h; char name[25]; };
[[gnu::section(".ewram.bss")]] static Region sRegions[213];
[[gnu::section(".ewram.bss")]] static u16 sDimensions[441][2];
[[gnu::section(".ewram.bss")]] static u32 sTicks, sLastRegion, sLastMarker;
[[gnu::section(".ewram.bss")]] static bool sReady, sWasLive;
static volatile u16* const sMap = (volatile u16*)0x06206800;
static volatile u16* const sWorld = (volatile u16*)0x06206000;
static volatile u16* const sMarker = (volatile u16*)0x06207000;

// Original 5x7 glyphs, packed as five-bit rows. No game assets are reused.
struct Glyph { char character; u8 rows[7]; };
static const Glyph sGlyphs[] = {
    {'0',{14,17,19,21,25,17,14}}, {'1',{4,12,4,4,4,4,14}},
    {'2',{14,17,1,2,4,8,31}}, {'3',{30,1,1,14,1,1,30}},
    {'4',{2,6,10,18,31,2,2}}, {'5',{31,16,16,30,1,1,30}},
    {'6',{14,16,16,30,17,17,14}}, {'7',{31,1,2,4,8,8,8}},
    {'8',{14,17,17,14,17,17,14}}, {'9',{14,17,17,15,1,1,14}},
    {'A',{14,17,17,31,17,17,17}}, {'B',{30,17,17,30,17,17,30}},
    {'C',{14,17,16,16,16,17,14}}, {'D',{30,17,17,17,17,17,30}},
    {'E',{31,16,16,30,16,16,31}}, {'F',{31,16,16,30,16,16,16}},
    {'G',{14,17,16,23,17,17,15}}, {'H',{17,17,17,31,17,17,17}},
    {'I',{14,4,4,4,4,4,14}}, {'J',{7,2,2,2,18,18,12}},
    {'K',{17,18,20,24,20,18,17}}, {'L',{16,16,16,16,16,16,31}},
    {'M',{17,27,21,21,17,17,17}}, {'N',{17,25,21,19,17,17,17}},
    {'O',{14,17,17,17,17,17,14}}, {'P',{30,17,17,30,16,16,16}},
    {'Q',{14,17,17,17,21,18,13}}, {'R',{30,17,17,30,20,18,17}},
    {'S',{15,16,16,14,1,1,30}}, {'T',{31,4,4,4,4,4,4}},
    {'U',{17,17,17,17,17,17,14}}, {'V',{17,17,17,17,17,10,4}},
    {'W',{17,17,17,21,21,21,10}}, {'X',{17,17,10,4,10,17,17}},
    {'Y',{17,17,10,4,4,4,4}}, {'Z',{31,1,2,4,8,16,31}},
    {'-',{0,0,0,31,0,0,0}}, {'/',{1,1,2,4,8,16,16}}
};

static void text(int x, int y, const char* value)
{
    while (*value) sMap[y * 32 + x++] = 0xF000 | (u8)*value++;
}

bool fusionScreenSupports(const GbaHeader& header)
{
    return header.gameCode == GAMECODE("BPEE") && header.softwareVersion == 0;
}

static bool readRom(u32 offset, void* out, unsigned size)
{
    UINT n = 0;
    return f_lseek(&gFile, offset) == FR_OK &&
        f_read(&gFile, out, size, &n) == FR_OK && n == size;
}

// Bounded decoder, used only at startup. Never call BIOS decompression on a
// paged guest pointer, and never make 8-bit stores to ARM9 VRAM.
static bool unpack(const u8* in, unsigned length, u8* out, unsigned size)
{
    if (length < 4 || in[0] != 0x10 ||
        (unsigned(in[1]) | unsigned(in[2]) << 8 | unsigned(in[3]) << 16) != size) return false;
    unsigned p = 4, n = 0;
    while (n < size)
    {
        if (p >= length) return false;
        u8 flags = in[p++];
        for (int bit = 7; bit >= 0 && n < size; --bit)
        {
            if (flags & (1 << bit))
            {
                if (p + 2 > length) return false;
                unsigned token = unsigned(in[p]) << 8 | in[p+1]; p += 2;
                unsigned count = (token >> 12) + 3, back = (token & 4095) + 1;
                if (back > n || count > size - n) return false;
                while (count--) { out[n] = out[n-back]; ++n; }
            }
            else
            {
                if (p >= length) return false;
                out[n++] = in[p++];
            }
        }
    }
    return true;
}

static char letter(u8 c)
{
    if (c >= 0xBB && c <= 0xD4) return 'A' + c - 0xBB;
    if (c >= 0xD5 && c <= 0xEE) return 'A' + c - 0xD5;
    if (c >= 0xA1 && c <= 0xAA) return '0' + c - 0xA1;
    if (c == 0xAE) return '-';
    return ' ';
}

[[gnu::section(".ewram"), gnu::noinline]] static bool loadMap()
{

    // BPEE rev 0 symbols: pret/pokeemerald. All artwork, names and geometry
    // are read from the user's ROM; nothing is embedded in the template.
    constexpr unsigned base = 0x59F73C, size = 0x5A1B24 - base;
    auto raw = std::make_unique<u8[]>(size);
    auto decoded = std::make_unique<u8[]>(0x3A40);
    if (!raw || !decoded) return false;
    if (!readRom(base, raw.get(), size) ||
        !unpack(raw.get()+0x59F77C-base, 0xD64, decoded.get(), 0x3A40)) return false;

    auto vram = (volatile u16*)0x06200000;
    for (unsigned i = 0; i < 0x3A40/2; ++i)
        vram[i] = decoded[2*i] | unsigned(decoded[2*i+1]) << 8;
    if (!unpack(raw.get()+0x5A04E0-base, 0x34C, decoded.get(), 4096)) return false;
    for (unsigned y = 0; y < 20; ++y)
        for (unsigned x = 0; x < 30; ++x)
            sWorld[(y+2)*32+x+1] = decoded[y*64+x];
    auto palette = (volatile u16*)0x05000400;
    for (unsigned i = 0; i < 32; ++i) palette[112+i] = ((const u16*)raw.get())[i];
    for (unsigned gender = 0; gender < 2; ++gender)
    {
        const u16* colors = (const u16*)(raw.get()+0x5A082C-base+gender*160);
        for (unsigned i = 0; i < 16; ++i) palette[208+gender*16+i] = colors[i];
        const u16* pixels = colors+16;
        auto tiles = (volatile u16*)(0x06204000+128*32+gender*128);
        for (unsigned i = 0; i < 64; ++i) tiles[i] = pixels[i];
    }
    for (unsigned i = 0; i < 213; ++i)
    {
        const u8* entry = raw.get()+0x5A147C-base+i*8;
        auto& r = sRegions[i];
        r.x=entry[0]; r.y=entry[1]; r.w=entry[2]; r.h=entry[3];
        u32 address = *(const u32*)(entry+4);
        if (address < 0x085A0B10 || address >= 0x085A147C) return false;
        unsigned at = address-0x08000000-base, n = 0;
        while (n < 24 && at < size && raw[at] != 0xFF) r.name[n++] = letter(raw[at++]);
        r.name[n] = 0;
    }
    // Cache layout sizes. Guest ROM addresses cannot be dereferenced from an
    // interrupt: the VM pages those separately. No SD work happens in VBlank.

    // The runtime's DTCM stack borders VM dispatch tables. Keep this 1.7 KiB
    // startup table on the heap; a local array corrupts the BIOS MSR handler.
    raw.reset(); decoded.reset();
    auto pointers = std::make_unique<u32[]>(441);
    if (!pointers) return false;
    if (!readRom(0x481DD4, pointers.get(), 441*sizeof(u32))) return false;
    for (unsigned i = 0; i < 441; ++i)
    {

        u32 dims[2];
        if (pointers[i] < 0x08000000 || pointers[i] > 0x08FFFFF8 ||
            !readRom(pointers[i]-0x08000000, dims, sizeof(dims))) return false;
        sDimensions[i][0] = dims[0] <= 1024 ? dims[0] : 0;
        sDimensions[i][1] = dims[1] <= 1024 ? dims[1] : 0;
    }
    return true;
}

void fusionScreenInitialize()
{

    displayAudioInitialize();
    sys_setMainEngineToTopScreen();
    sys_set2DGraphicsSubPower(true);
    sysipc_setTopBacklight(true); sysipc_setBottomBacklight(true);
    REG_DISPCAPCNT = 0;
    mem_setVramCMapping(MEM_VRAM_C_LCDC); mem_setVramDMapping(MEM_VRAM_D_LCDC);
    mem_setVramHMapping(MEM_VRAM_H_SUB_BG_00000);
    auto frame = (volatile u32*)0x06840000;
    for (unsigned i=0; i<0x40000/4; ++i) frame[i]=0;
    REG_DISPCNT_SUB=0x10000; REG_MASTER_BRIGHT_SUB=0; REG_BLDCNT_SUB=0;
    REG_BG0CNT_SUB=(1<<2)|(13<<8);
    REG_BG1CNT_SUB=2|(1<<7)|(12<<8); // original 8bpp map tiles
    REG_BG2CNT_SUB=1|(1<<2)|(14<<8); // original trainer icon, independent scroll
    REG_BG0HOFS_SUB=REG_BG0VOFS_SUB=REG_BG1HOFS_SUB=REG_BG1VOFS_SUB=0;
    REG_BG2HOFS_SUB=REG_BG2VOFS_SUB=508; // four-pixel centering within map cell
    auto vram=(volatile u32*)0x06200000;
    for (unsigned i=0; i<0x7800/4; ++i) vram[i]=0;
    for (unsigned i=0; i<1024; ++i) sWorld[i]=233;
    auto font=(volatile u32*)0x06204000;
    for (const auto& glyph:sGlyphs)
        for (int y=0;y<7;++y)
        {
            u32 pixels=0;
            for (int x=0;x<5;++x) if(glyph.rows[y]&(16>>x)) pixels|=1u<<((x+1)*4);
            font[(u8)glyph.character*8+y]=pixels;
        }

    sReady=loadMap();
    gEmeraldMapState[4]=sReady;
    dc_flushRange((const void*)gEmeraldMapState,32);

    auto palette=(volatile u16*)0x05000400;
    palette[0]=1|(3<<5)|(3<<10); palette[241]=18|(30<<5)|(23<<10);
    text(1,0,"HOENN");
    sTicks=0; sLastRegion=sLastMarker=0xFFFFFFFF; sWasLive=false;
    gFusionScreenActive=1;
    REG_DISPCNT=(REG_DISPCNT&~0xF0000)|0xA0000;
}

[[gnu::noinline]] static void updateMap()
{
    if (!sReady) return;
    const u32 callback=*(volatile const u32*)0x030022C4;
    // Title/new-game callbacks invalidate the previous play session. Menus
    // and battles retain the last confirmed overworld location.
    if ((callback>=0x080AA7A4 && callback<0x080AAF00) ||
        (callback>=0x0802F6B0 && callback<0x08032000) ||
        (callback>=0x0816CC00 && callback<0x0816D000))
    {
        REG_DISPCNT_SUB=0x10000; sWasLive=false;
        if(gEmeraldMapState[0]) { gEmeraldMapState[0]=0; dc_flushRange((const void*)gEmeraldMapState,32); }
        sLastRegion=0xFFFFFFFF;
        return;
    }
    if (callback!=0x08085E5D && callback!=0x08085E51) return;
    const u32 save=*(volatile const u32*)0x03005D8C;
    const u32 trainer=*(volatile const u32*)0x03005D90;
    if ((save&3) || save<0x02000000 || save>0x0203C000 ||
        (trainer&3) || trainer<0x02000000 || trainer>0x0203F000) return;
    unsigned section=*(volatile const u8*)0x0203732C;
    unsigned layout=*(volatile const u16*)0x0203732A;
    if (section>=213 || section==84 || !layout || layout>441) return;
    const auto& r=sRegions[section];
    if (!r.w || !r.h || r.x+r.w>28 || r.y+r.h>15) return;
    unsigned x=0,y=0;
    const unsigned type=*(volatile const u8*)0x0203732F;
    if (type==1 || type==2 || type==3 || type==5 || type==6)
    {
        int px=*(volatile const s16*)save, py=*(volatile const s16*)(save+2);
        unsigned dx=sDimensions[layout-1][0]/r.w, dy=sDimensions[layout-1][1]/r.h;
        x=px>0 ? unsigned(px)/(dx?dx:1) : 0;
        y=py>0 ? unsigned(py)/(dy?dy:1) : 0;
        if(x>=r.w) x=r.w-1;
        if(y>=r.h) y=r.h-1;
    }
    else if(sWasLive && section==sLastRegion)
    {
        // Interiors keep their last outside cell instead of using room coords.
        x=gEmeraldMapState[2]-r.x; y=gEmeraldMapState[3]-r.y;
        if(x>=r.w) x=0;
        if(y>=r.h) y=0;
    }
    x+=r.x; y+=r.y;
    unsigned gender=*(volatile const u8*)(trainer+8)==1;
    unsigned marker=(y+3)*32+x+1, key=marker|(gender<<16);
    if(key!=sLastMarker)
    {
        if(sLastMarker!=0xFFFFFFFF)
        {
            unsigned old=sLastMarker&0xFFFF;
            sMarker[old]=sMarker[old+1]=sMarker[old+32]=sMarker[old+33]=0;
        }
        unsigned tile=128+gender*4, bank=(13+gender)<<12;
        sMarker[marker]=bank|tile; sMarker[marker+1]=bank|(tile+1);
        sMarker[marker+32]=bank|(tile+2); sMarker[marker+33]=bank|(tile+3);
        sLastMarker=key;
    }
    if(section!=sLastRegion)
    {
        text(1,23,"                              "); text(1,23,r.name);
        sLastRegion=section;
    }
    sWasLive=true;
    if(!gEmeraldMapState[0] || gEmeraldMapState[1]!=section ||
        gEmeraldMapState[2]!=x || gEmeraldMapState[3]!=y)
    {
        gEmeraldMapState[0]=1; gEmeraldMapState[1]=section;
        gEmeraldMapState[2]=x; gEmeraldMapState[3]=y;
        dc_flushRange((const void*)gEmeraldMapState,32);
    }
    REG_DISPCNT_SUB=0x10700;
}

// Keep the every-frame path tiny: the renderer's large stack frame and code
// must not disturb the guest's instruction-cache working set on skipped ticks.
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
