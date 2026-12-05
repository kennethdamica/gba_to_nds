#include "common.h"
#include "DisplayAudio.h"
#include "Peripherals/DmaTransfer.h"
#include "Core/Environment.h"
#include <libtwl/gfx/gfxStatus.h>
extern "C" {
void dma_dmaSound(u32 channel);
[[gnu::section(".ewram.bss"), gnu::aligned(8)]] u32 gDisplayAudioStack[128];
[[gnu::section(".ewram.bss")]] volatile u32 gDisplayAudioDebug[4];
void displayServiceAudioImpl()
{
    ++gDisplayAudioDebug[0];
    // Respect exactly the active sound DMA channels used by emu_arm7Irq.
    if(dma_state.dmaFlags & DMA_FLAG_SOUND(1)) { dma_dmaSound(1); ++gDisplayAudioDebug[1]; }
    if(dma_state.dmaFlags & DMA_FLAG_SOUND(2)) { dma_dmaSound(2); ++gDisplayAudioDebug[2]; }
    if(gDisplayAudioStack[0]!=0xDEAD57AC) ++gDisplayAudioDebug[3];
}
}
extern "C" {
[[gnu::section(".ewram.bss")]] unsigned gDisplayScaleMode;
// frames, most recent start/end scanline, maximum elapsed scanlines, overruns
[[gnu::section(".ewram.bss")]] unsigned gDisplayScaleDebug[5];
void displayScaleFrame();
}
void displayAudioInitialize()
{
    gDisplayAudioStack[0]=0xDEAD57AC;
    gDisplayScaleMode=Environment::IsDsiMode();
}
void displayCopyEnlarged()
{
    unsigned start=REG_VCOUNT;
    displayScaleFrame();
    unsigned end=REG_VCOUNT;
    unsigned elapsed=end>=start?end-start:end+263-start;
    ++gDisplayScaleDebug[0];
    gDisplayScaleDebug[1]=start; gDisplayScaleDebug[2]=end;
    if(elapsed>gDisplayScaleDebug[3]) gDisplayScaleDebug[3]=elapsed;
    if(start>=192 && end<192) ++gDisplayScaleDebug[4];
}
