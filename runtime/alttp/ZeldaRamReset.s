// Intercept RegisterRamReset before the BIOS clears guest code memory.
// This runs in the host SVC exception, with physical IRQs disabled. r13 is
// scratch at vm_swi entry; guest r13 and SPSR are untouched.
.section ".zelda.hot", "ax"
.arm
#include "AsmMacros.inc"

arm_func zeldaRamResetSwi
    ldrb r13, [lr, #-2]
    cmp r13, #1
    ldrne pc,= zeldaRamResetSwiReturn
    tst r0, #11
    ldreq pc,= zeldaRamResetSwiReturn
    ldr sp,= dtcmStackEnd
    push {r0-r3,r12,lr}
    bl zeldaInvalidateResetRam
    pop {r0-r3,r12,lr}
    ldr pc,= zeldaRamResetSwiReturn
    .pool
