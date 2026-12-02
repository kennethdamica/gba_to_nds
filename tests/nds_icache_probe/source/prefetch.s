.syntax unified
.arm
.text
.global run_prefetch_case
.type run_prefetch_case,%function
run_prefetch_case:
    push {r4-r11,lr}
    mov r12,r1
    mov r10,r0
    mov r4,sp
    mrc p15,0,r5,c1,c0,0
    mrc p15,0,r6,c6,c7,0
    mrc p15,0,r7,c5,c0,3
    mov r11,#0x01000000
    ldr r8,[r11,#12]
    ldr r9,[r11,#16]
    ldr r0,=0xE51FF004
    str r0,[r11,#12]
    ldr r0,=prefetch_handler
    str r0,[r11,#16]
    ldr r0,=0x02080017
    mcr p15,0,r0,c6,c7,0
    bic r0,r7,#0xF0000000
    mcr p15,0,r0,c5,c0,3
    bic r0,r5,#0x2000
    orr r0,r0,#1
    mcr p15,0,r0,c1,c0,0
    cmp r12,#0
    bne sequential
    adr r0,thumb_pop+1
    bx r0
sequential:
    ldr r0,=0x0207fffe
    ldr r1,=0x46c0 // nop at the end of an executable page
    strh r1,[r0]
    mcr p15,0,r0,c7,c10,1
    mov r1,#0
    mcr p15,0,r1,c7,c10,4
    mcr p15,0,r1,c7,c5,0
    add r0,r0,#1
    bx r0
.thumb
thumb_pop:
    ldr r0,=0x02080001
    push {r0}
    pop {pc}
.arm
prefetch_return:
    mov sp,r4 // also recover on a failing emulator
    mcr p15,0,r7,c5,c0,3
    mcr p15,0,r6,c6,c7,0
    mcr p15,0,r5,c1,c0,0
    str r8,[r11,#12]
    str r9,[r11,#16]
    pop {r4-r11,pc}
prefetch_handler:
    stmia r10,{sp}^ // interrupted user/system SP must include the POP
    nop
    ldr r0,[r10]
    cmp r12,#0
    cmpeq r0,r4
    beq check_pass
    cmp r12,#1
    ldreq r1,=0x02080004
    cmpeq lr,r1
check_pass:
    moveq r0,#1
    movne r0,#0
    str r0,[r10]
    mrs r0,spsr
    bic r0,r0,#0x20
    msr spsr,r0
    ldr lr,=prefetch_return
    movs pc,lr
.size run_prefetch_case,.-run_prefetch_case
