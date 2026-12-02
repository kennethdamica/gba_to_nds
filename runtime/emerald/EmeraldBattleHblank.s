.syntax unified
.arm
.section ".itcm", "ax"
.align 2
.global emeraldBattleHblank
.type emeraldBattleHblank, %function
// BPEE0 HBlankCB_Slice: copy the active scanline's horizontal offset to
// BG1/2/3. The guest's IRQ dispatcher plus trapped I/O can overrun HBlank
// on DS Lite. Keep the game's tables, transition task and window DMA intact.
// Other callbacks still go through the normal VM interrupt path.
emeraldBattleHblank:
    ldr lr,= gFusionScreenActive
    ldr lr, [lr]
    cmp lr, #0
    beq 3f
    ldr r13,= 0x030022D0 // gMain.hblankCallback
    ldr lr, [r13]
    ldr r13,= 0x08148729 // HBlankCB_Slice, Thumb
    cmp lr, r13
    bne 3f
    // Consume only the guest HBlank flag. The existing handler below still
    // performs HBlank DMA, and all other pending interrupt bits survive.
    bic r4, r4, #2
    ldr sp,= dtcmIrqStackEnd
    push {r0-r3,r12}
    mov r0, #0x04000000
    // A long preceding IRQ may leave a stale HBlank request pending during
    // active display. Do not change scroll midway through that visible line.
    // Sample DISPSTAT and VCOUNT together so their phase/line cannot disagree.
    ldr r1, [r0, #4]
    tst r1, #2
    beq 2f
    mov r1, r1, lsr #16
    cmp r1, #160
    bhs 2f
    ldr r2,= 0x020393A8 // gScanlineEffectRegBuffers[1]
    add r2, r2, r1, lsl #1
    ldrh r2, [r2]
    strh r2, [r0, #0x14] // BG1HOFS
    strh r2, [r0, #0x18] // BG2HOFS
    strh r2, [r0, #0x1C] // BG3HOFS
    ldrh r12, [r0, #6] // sample before diagnostic bookkeeping
    ldr r3,= gEmeraldBattleHblankDebug
    ldr r2, [r3]
    add r2, r2, #1
    str r2, [r3]
    cmp r12, r1
    ldrne r2, [r3, #4]
    addne r2, r2, #1
    strne r2, [r3, #4]
2:
    // Preserve HBlankIntr's two bookkeeping writes as well as its callback.
    ldr r0,= 0x03007FF8 // guest BIOS INTR_CHECK
    ldrh r1, [r0]
    orr r1, r1, #2
    strh r1, [r0]
    ldr r0,= 0x030022DC // gMain.intrCheck
    ldrh r1, [r0]
    orr r1, r1, #2
    strh r1, [r0]
    pop {r0-r3,r12}
3:  b emeraldBattleHblankReturn
.ltorg
.size emeraldBattleHblank, .-emeraldBattleHblank

.section ".dtcm", "aw"
.align 2
.global gEmeraldBattleHblankDebug
gEmeraldBattleHblankDebug:
    .word 0, 0 // scanlines handled, writes crossing into another scanline
