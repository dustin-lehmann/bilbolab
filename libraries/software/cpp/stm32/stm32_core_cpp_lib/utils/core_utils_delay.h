/*
 * core_utils_delay.h
 *
 *  Microsecond busy-wait delay based on the DWT cycle counter (Cortex-M3/M4/M7).
 *  Use osDelay()/HAL_Delay() for anything longer than a few hundred microseconds.
 */

#ifndef UTILS_CORE_UTILS_DELAY_H_
#define UTILS_CORE_UTILS_DELAY_H_

#include <stdint.h>

void core_utils_delay_us_init();      // enables the cycle counter; called automatically on first use
void delayMicroseconds(uint32_t us);  // Arduino-style name, used by ported drivers
uint32_t micros();                    // microsecond counter; wraps every 2^32 cycles (~25 s at 170 MHz), so do not subtract two readings
uint32_t cycles();                    // raw cycle counter, wraps at 2^32: use (cycles() - start) for durations
uint32_t cyclesToMicros(uint32_t cycles);

#endif /* UTILS_CORE_UTILS_DELAY_H_ */
