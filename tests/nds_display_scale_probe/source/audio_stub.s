// Deliberately clobber every volatile argument register, as audio refill may.
.arm
.text
.align 2
.global displayServiceAudio
.type displayServiceAudio, %function
displayServiceAudio:
    ldr r0, =soundChecks
    ldr r1, [r0]
    add r1, r1, #1
    str r1, [r0]
    mov r0, #0x11
    mov r1, #0x22
    mov r2, #0x33
    mov r3, #0x44
    mov r12, #0x55
    bx lr
.pool
