// Original regression for ARM946E-S instruction-cache lockdown/debug access.
#include <nds.h>
static u32 code[512] __attribute__((aligned(2048)));
static u32 results[8];
extern void run_prefetch_case(u32* result, u32 sequential);

__attribute__((section(".itcm"), noinline)) static void probe(void) {
    u32 control, index, tag, value, zero=0, load=0x80000000, locked=1;
    __asm__ volatile("mrc p15,0,%0,c1,c0,0" : "=r"(control));
    value=(control|BIT(12))&~1u; // cache on, MPU off during this isolated probe
    __asm__ volatile("mcr p15,0,%0,c1,c0,0" :: "r"(value) : "memory");
    __asm__ volatile("mcr p15,0,%0,c7,c5,0" :: "r"(zero));
    __asm__ volatile("mcr p15,0,%0,c9,c0,1" :: "r"(load));
    __asm__ volatile("mcr p15,0,%0,c7,c13,1" :: "r"(code));
    index=0;
    __asm__ volatile("mcr p15,3,%0,c15,c0,0" :: "r"(index));
    __asm__ volatile("mrc p15,3,%0,c15,c3,0" : "=r"(value));
    results[0]=(value==0xE3A0002A); // mov r0,#42
    tag=0x08000010;
    __asm__ volatile("mcr p15,3,%0,c15,c1,0" :: "r"(tag));
    __asm__ volatile("mrc p15,3,%0,c15,c1,0" : "=r"(value));
    results[1]=(value==tag);
    __asm__ volatile("mcr p15,0,%0,c9,c0,1" :: "r"(locked));
    results[2]=((u32(*)(void))0x08000000)()==42;
    value=0xE3A0004D; // retagged code changes only in cache
    __asm__ volatile("mcr p15,3,%0,c15,c3,0" :: "r"(value));
    results[3]=((u32(*)(void))0x08000000)()==77;
    results[4]=(code[0]==0xE3A0002A);
    __asm__ volatile("mcr p15,0,%0,c7,c5,2" :: "r"(index));
    __asm__ volatile("mrc p15,3,%0,c15,c1,0" : "=r"(value));
    results[5]=!(value&16);
    __asm__ volatile("mcr p15,0,%0,c9,c0,1" :: "r"(zero));
    __asm__ volatile("mcr p15,0,%0,c7,c5,0" :: "r"(zero));
    __asm__ volatile("mcr p15,0,%0,c1,c0,0" :: "r"(control) : "memory");
}
int main(void) {
    code[0]=0xE3A0002A; code[1]=0xE12FFF1E; // return 42
    DC_FlushRange(code,sizeof(code));
    REG_IME=0; probe(); run_prefetch_case(&results[6],0); run_prefetch_case(&results[7],1); REG_IME=1;
    powerOn(POWER_ALL_2D); lcdMainOnTop(); videoSetMode(MODE_5_2D);
    vramSetBankA(VRAM_A_MAIN_BG);
    u16* pixels=bgGetGfxPtr(bgInit(2,BgType_Bmp16,BgSize_B16_256x256,0,0));
    for(int y=0;y<192;y++)for(int x=0;x<256;x++)
        pixels[y*256+x]=BIT(15)|(results[(y*8)/192]?RGB15(0,31,0):RGB15(31,0,0));
    while(1)swiWaitForVBlank();
}
