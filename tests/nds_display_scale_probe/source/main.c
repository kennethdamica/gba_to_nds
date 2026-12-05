// Pixel/bounds checks execute the exact production ARM enlargement routine.
#include <nds.h>
#include <stdint.h>
extern void displayScaleFrame(void);
volatile unsigned soundChecks;
static uint16_t pixel(unsigned x, unsigned y) {
    return 0x8000 | (x&31) | ((y&31)<<5) | (((x/32+y/32)&31)<<10);
}
int main(void) {
    powerOn(POWER_ALL_2D);
    lcdMainOnTop();
    vramSetBankC(VRAM_C_LCD);
    vramSetBankD(VRAM_D_LCD);
    REG_DISPCNT = MODE_FB2;
    volatile uint16_t* source=(volatile uint16_t*)0x06860000;
    volatile uint16_t* target=(volatile uint16_t*)0x06840000;
    for(unsigned i=0;i<65536;i++) {
        unsigned x=i%256, y=i/256;
        source[i]=(x<240 && y<160)?pixel(x,y):0xFC1F;
        target[i]=i<49152?0:0x1234;
    }
    swiWaitForVBlank();
    unsigned start=REG_VCOUNT;
    displayScaleFrame();
    unsigned end=REG_VCOUNT;
    unsigned bad=0, changed=0, first=~0u;
    for(unsigned i=0;i<65536;i++) {
        unsigned x=i%256,y=i/256;
        uint16_t expected=i>=49152?0x1234:0;
        if(y>=10 && y<181) expected=pixel((x*15+7)/16,((y-10)*15+7)/16);
        if(target[i]!=expected) {if(!bad) first=i; ++bad;}
        uint16_t original=(x<240 && y<160)?pixel(x,y):0xFC1F;
        if(source[i]!=original) ++changed;
    }
    volatile unsigned* report=(volatile unsigned*)0x023F0000;
    report[0]=0x5343414C;report[1]=bad;report[2]=changed;report[3]=soundChecks;
    report[4]=first;report[5]=start;report[6]=end;report[7]=0x50415353;
    DC_FlushRange((void*)report,32);
    while(1) swiWaitForVBlank();
}
