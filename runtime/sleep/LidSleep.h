#pragma once

// One dedicated cache line, shared by the two CPUs. No guest memory is used.
enum { LID_AWAKE, LID_REQUESTED, LID_PARKED, LID_SLEEPING };
enum { LID_SLEEP_MAGIC = 0x534C4944 };
struct LidSleepShared
{
    volatile u32 magic, state, sleeps, wakes, cancelled, saveFlushes, reserved[2];
};

#ifdef ARM7
void lidSleepRegister(u32 address);
void lidSleepUpdate();
#else
extern "C" u32 lidSleepInitialize();
extern "C" void lidSleepVBlank();
#endif
