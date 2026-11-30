/*
 * core_utils_delay.cpp
 */

#include "core_utils_delay.h"
#include "../core_includes.h"

void core_utils_delay_us_init() {
	CoreDebug->DEMCR = CoreDebug->DEMCR | CoreDebug_DEMCR_TRCENA_Msk;
#if (__CORTEX_M == 7U)
	DWT->LAR = 0xC5ACCE55;  // unlock the DWT on Cortex-M7
#endif
	DWT->CYCCNT = 0;
	DWT->CTRL = DWT->CTRL | DWT_CTRL_CYCCNTENA_Msk;
}

static inline void ensure_running() {
	if (!(DWT->CTRL & DWT_CTRL_CYCCNTENA_Msk)) {
		core_utils_delay_us_init();
	}
}

void delayMicroseconds(uint32_t us) {
	ensure_running();
	uint32_t start = DWT->CYCCNT;
	uint32_t cycles = us * (SystemCoreClock / 1000000U);
	while ((DWT->CYCCNT - start) < cycles) {
	}
}

uint32_t micros() {
	ensure_running();
	return DWT->CYCCNT / (SystemCoreClock / 1000000U);
}

uint32_t cycles() {
	ensure_running();
	return DWT->CYCCNT;
}

uint32_t cyclesToMicros(uint32_t c) {
	return c / (SystemCoreClock / 1000000U);
}
