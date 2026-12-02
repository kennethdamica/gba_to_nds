#include "common.h"
#include <libtwl/rtos/rtosIrq.h>
#include <libtwl/sio/sio.h>
#include <libtwl/spi/spiPmic.h>
#include "LidSleep.h"

static volatile LidSleepShared* sShared;
static bool sPending;
static volatile bool sClosed;

// Sample alongside ARM7's VBlank notification, before scheduling main-thread
// work. The slow power/storage handshake never runs in the interrupt handler.
void lidSleepScan() { sClosed = REG_RCNT0_H & RCNT0_H_DATA_LID; }

void lidSleepRegister(u32 address)
{
    if (address >= 0x02040000 && address <= 0x021FFFE0 && !(address & 31))
        sShared = (volatile LidSleepShared*)address;
}

static bool closed() { return REG_RCNT0_H & RCNT0_H_DATA_LID; }

[[gnu::noinline]] static void updatePendingSleep()
{
    if (!sShared) return; // bootstrap/extraction and runtime setup are not ready
    // The open-lid fast path touches only ARM7-local RAM and the lid register.
    // Main RAM belongs to the running VM; avoid needless bus contention there.
    if (!sPending)
    {
        if (sClosed)
        {
            sShared->state = LID_REQUESTED;
            sPending = true;
        }
        return;
    }
    if (sShared->state != LID_PARKED) return;

    // Main-thread entry means touch SPI is idle. Disabling CPU IRQs also
    // prevents SPI services and the audio mixer from preempting this sequence.
    u32 irq = rtos_disableIrqs();
    u32 ie = REG_IE;
    REG_IE = RTOS_IRQ_PMIC; // lid-open interrupt, the DS sleep wake source
    REG_IF = RTOS_IRQ_PMIC;
    if (closed())
    {
        u8 power = pmic_readRegister(PMIC_REG_CONTROL);
        u16 sound = REG_SOUNDCNT;
        REG_SOUNDCNT = sound & ~0x7F; // silence headphones as well as speaker
        pmic_writeRegister(PMIC_REG_CONTROL, PMIC_CONTROL_POWER_LED_BLINK_SLOW |
            PMIC_CONTROL_AMP_MUTE);
        ++sShared->sleeps;
        sShared->state = LID_SLEEPING;
        swiSleep();
        // Do not restart channels or timers: that would desynchronize the PCM
        // ring buffer. Restore exactly the pre-sleep power and volume settings.
        pmic_writeRegister(PMIC_REG_CONTROL, power);
        REG_SOUNDCNT = sound;
        ++sShared->wakes;
    }
    else
    {
        // A quick close/open still completes the handshake, without sleeping.
        ++sShared->cancelled;
    }
    REG_IF = RTOS_IRQ_PMIC;
    REG_IE = ie;
    sShared->state = LID_AWAKE;
    sPending = false;
    rtos_restoreIrqs(irq);
}

void lidSleepUpdate()
{
    if (sClosed || sPending) updatePendingSleep();
}
