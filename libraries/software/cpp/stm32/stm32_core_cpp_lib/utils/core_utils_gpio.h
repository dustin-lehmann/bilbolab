/*
 * core_utils_gpio.h
 *
 *  Created on: 8 Jul 2022
 *      Author: Dustin Lehmann
 */

#ifndef UTILS_CORE_UTILS_GPIO_H_
#define UTILS_CORE_UTILS_GPIO_H_

#include "../core_includes.h"
#include "core_utils_Callback.h"

typedef enum core_utils_gpio_type_t {
	CORE_UTILS_GPIO_INPUT = 0, CORE_UTILS_GPIO_OUTPUT = 1,
} core_utils_gpio_type_t;

typedef enum core_utils_gpio_interrupt_id {
	CORE_UTILS_GPIO_INTERRUPT_EXTI = 0,
} core_utils_gpio_interrupt_id;

typedef enum core_utils_gpio_pull_t {
	CORE_UTILS_GPIO_NOPULL = 0, CORE_UTILS_GPIO_PULLUP = 1, CORE_UTILS_GPIO_PULLDOWN = 2,
} core_utils_gpio_pull_t;

typedef enum core_utils_gpio_edge_t {
	CORE_UTILS_GPIO_EDGE_RISING = 0, CORE_UTILS_GPIO_EDGE_FALLING = 1, CORE_UTILS_GPIO_EDGE_BOTH = 2,
} core_utils_gpio_edge_t;

/* One callback per EXTI line (0 ... 15); the line is the pin number, independent of the port. */
void core_utils_gpio_registerExtiCallback(uint16_t line, core_utils_Callback<void,void> callback);
void core_utils_gpio_registerExtiCallback(uint16_t line, void (* function) (void));

class core_utils_GPIO {
public:
	core_utils_GPIO(){

	}
	core_utils_GPIO(GPIO_TypeDef *GPIOx, uint16_t pin);
	void write(uint8_t value);
	void set();
	void reset();
	void toggle();
	uint8_t read();

	/* Interrupt callback for the EXTI line of this pin (the pin must be configured as EXTI,
	 * either in CubeMX or with configureInterrupt()). */
	void registerInterrupt(core_utils_gpio_interrupt_id callback_id,
			core_utils_Callback<void, void> callback);
	void registerInterrupt(core_utils_Callback<void, void> callback);
	void registerInterrupt(void (*function)(void));

	/* Runtime (re)configuration, e.g. for expansion-header pins */
	void configureOutput(uint8_t initial_value = 0, bool open_drain = false);
	void configureInput(core_utils_gpio_pull_t pull = CORE_UTILS_GPIO_NOPULL);
	void configureInterrupt(core_utils_gpio_edge_t edge, core_utils_gpio_pull_t pull = CORE_UTILS_GPIO_NOPULL, uint8_t priority = 5);

	GPIO_TypeDef *GPIOx;
	uint16_t pin;
};

#endif /* UTILS_CORE_UTILS_GPIO_H_ */
