#include "common.h"
#include "LidSleep.h"
#include "cp15.h"
#include "Save/Save.h"
#include "Application/DisplayAudio.h"

extern "C" {
[[gnu::section(".ewram.bss"), gnu::aligned(32)]] LidSleepShared gLidSleep;
}

static void publish()
{
    dc_flushRange(&gLidSleep, sizeof(gLidSleep));
    asm volatile("mcr p15, 0, %0, c7, c10, 4" :: "r"(0) : "memory");
}

extern "C" u32 lidSleepInitialize()
{
    gLidSleep.magic = LID_SLEEP_MAGIC;
    gLidSleep.state = LID_AWAKE;
    publish();
    return (u32)&gLidSleep;
}

extern "C" void lidSleepVBlank()
{
    dc_invalidateLine(&gLidSleep);
    if (gLidSleep.state != LID_REQUESTED) return;

    // Only park an actual guest instruction. A nested host IRQ can interrupt
    // FatFs/ROM-cache work; waiting there would strand an outstanding transfer.
    u32 interrupted;
    asm volatile("mrs %0, spsr" : "=r"(interrupted));
    if ((interrupted & 0x1F) != 0x10) return;

    dc_invalidateLine(&gGbaSaveShared);
    if (gGbaSaveShared.saveDataSize && gGbaSaveShared.saveState != GBA_SAVE_STATE_CLEAN)
    {
        sav_writeSaveToFile();
        ++gLidSleep.saveFlushes;
    }
    // Also commit buffered flash/EEPROM writes. No save is created by sleeping.
    f_sync(&gSaveFile);
    gLidSleep.state = LID_PARKED;
    publish();
    do
    {
        // ARM7 may need one more VBlank to see the acknowledgement. Keep its
        // FIFO fed during this short handshake. BIOS sleep stops both CPUs and
        // hardware clocks, preserving channel positions and timer counters.
        displayServiceAudio();
        dc_invalidateLine(&gLidSleep);
    } while (gLidSleep.state != LID_AWAKE);
}
