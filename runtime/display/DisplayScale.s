// Original 16/15 nearest-neighbor enlargement, 240x160 -> 256x171.
// Runs from executable VRAM, leaving the fixed ITCM guest handlers untouched.
// Input capture is D with a 256-pixel stride; output is C, rows 10..180.
// No DMA channels, extra framebuffer, or guest video registers are borrowed.
.section ".text.displayScaleFrame", "ax"
.arm
.align 2
.global displayScaleFrame
.type displayScaleFrame, %function
displayScaleFrame:
    push {r4-r11,lr}
    sub sp, sp, #4 // 8-byte alignment for sound refill calls
    ldr r0, =0x06860000
    ldr r1, =0x06841400
    mov r2, #7 // center-sampled source coordinate: (15*y+7)/16
    mov r3, #171
.Lrow:
    mov r12, #8 // eight 30-pixel groups become 32 pixels each
.Lgroup:
    ldmia r0!, {r4-r11} // source pixels 0..15
    stmia r1!, {r4-r7}  // output pixels 0..7
    mov r4, r7, lsr #16
    orr r4, r4, r8, lsl #16
    mov r5, r8, lsr #16
    orr r5, r5, r9, lsl #16
    mov r6, r9, lsr #16
    orr r6, r6, r10, lsl #16
    mov r7, r10, lsr #16
    orr r7, r7, r11, lsl #16
    stmia r1!, {r4-r7} // repeat source pixel 7, then 8..14
    ldmia r0!, {r4-r10} // source pixels 16..29; r11 retains pixel 15
    mov lr, r11, lsr #16
    orr lr, lr, r4, lsl #16
    mov r4, r4, lsr #16
    orr r4, r4, r5, lsl #16
    mov r5, r5, lsr #16
    orr r5, r5, r6, lsl #16
    mov r6, r6, lsr #16
    orr r6, r6, r7, lsl #16
    str lr, [r1], #4
    stmia r1!, {r4-r6} // source pixels 15..22
    stmia r1!, {r7-r10} // repeat 22, then 23..29
    subs r12, r12, #1
    bne .Lgroup
    // r0 is now row+480. Advance or repeat the row without division.
    add r2, r2, #15
    cmp r2, #16
    subhs r2, r2, #16
    addhs r0, r0, #32
    sublo r0, r0, #480
    subs r3, r3, #1
    tst r3, #7
    bne .Lrow
    push {r0-r3,r12,lr}
    bl displayServiceAudio
    pop {r0-r3,r12,lr}
    cmp r3, #0
    bne .Lrow
    add sp, sp, #4
    pop {r4-r11,lr}
    bx lr
.size displayScaleFrame, .-displayScaleFrame
.pool
