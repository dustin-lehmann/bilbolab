/*
 * core_utils_gpio.cpp
 *
 *  Created on: Mar 15, 2023
 *      Author: lehmann_workstation
 */

#include "core_utils_gpio.h"

static void core_utils_gpio_enableClock(GPIO_TypeDef *GPIOx);
static IRQn_Type core_utils_gpio_extiIrq(uint16_t pin);

static core_utils_Callback<void, void> callbacks[16];
static void execute_gpio_callback(uint16_t gpio_pin);

core_utils_GPIO::core_utils_GPIO(GPIO_TypeDef *GPIOx, uint16_t pin) {
	this->GPIOx = GPIOx;
	this->pin = pin;
}

/* -------------------------------------------------------------------------------- */
void core_utils_GPIO::write(uint8_t value) {
	if (value) {
		HAL_GPIO_WritePin(GPIOx, pin, GPIO_PIN_SET);
	} else {
		HAL_GPIO_WritePin(GPIOx, pin, GPIO_PIN_RESET);
	}
}

/* -------------------------------------------------------------------------------- */
void core_utils_GPIO::toggle() {
	HAL_GPIO_TogglePin(GPIOx, pin);
}

/* -------------------------------------------------------------------------------- */
uint8_t core_utils_GPIO::read() {
	GPIO_PinState state = HAL_GPIO_ReadPin(GPIOx, pin);
	if (state == GPIO_PIN_SET) {
		return 1;
	} else {
		return 0;
	}
}

void core_utils_gpio_registerExtiCallback(uint16_t line,
		void (*function)(void)) {
	core_utils_gpio_registerExtiCallback(line,
			core_utils_Callback<void, void>(function));
}
/* -------------------------------------------------------------------------------- */
void core_utils_gpio_registerExtiCallback(uint16_t line,
		core_utils_Callback<void, void> callback) {
	switch (line) {
	case GPIO_PIN_0: {
		callbacks[0] = callback;
		break;
	}
	case GPIO_PIN_1: {
		callbacks[1] = callback;
		break;
	}
	case GPIO_PIN_2: {
		callbacks[2] = callback;
		break;
	}
	case GPIO_PIN_3: {
		callbacks[3] = callback;
		break;
	}
	case GPIO_PIN_4: {
		callbacks[4] = callback;
		break;
	}
	case GPIO_PIN_5: {
		callbacks[5] = callback;
		break;
	}
	case GPIO_PIN_6: {
		callbacks[6] = callback;
		break;
	}
	case GPIO_PIN_7: {
		callbacks[7] = callback;
		break;
	}
	case GPIO_PIN_8: {
		callbacks[8] = callback;
		break;
	}
	case GPIO_PIN_9: {
		callbacks[9] = callback;
		break;
	}
	case GPIO_PIN_10: {
		callbacks[10] = callback;
		break;
	}
	case GPIO_PIN_11: {
		callbacks[11] = callback;
		break;
	}
	case GPIO_PIN_12: {
		callbacks[12] = callback;
		break;
	}
	case GPIO_PIN_13: {
		callbacks[13] = callback;
		break;
	}
	case GPIO_PIN_14: {
		callbacks[14] = callback;
		break;
	}
	case GPIO_PIN_15: {
		callbacks[15] = callback;
		break;
	}
	}
}

/* -------------------------------------------------------------------------------- */
extern "C" {
void HAL_GPIO_EXTI_Callback(uint16_t gpio_pin) {
	execute_gpio_callback(gpio_pin);
}
}

static void execute_gpio_callback(uint16_t gpio_pin) {
	switch (gpio_pin) {
	case GPIO_PIN_0: {
		callbacks[0].call();
		break;
	}
	case GPIO_PIN_1: {
		callbacks[1].call();
		break;
	}
	case GPIO_PIN_2: {
		callbacks[2].call();
		break;
	}
	case GPIO_PIN_3: {
		callbacks[3].call();
		break;
	}
	case GPIO_PIN_4: {
		callbacks[4].call();
		break;
	}
	case GPIO_PIN_5: {
		callbacks[5].call();
		break;
	}
	case GPIO_PIN_6: {
		callbacks[6].call();
		break;
	}
	case GPIO_PIN_7: {
		callbacks[7].call();
		break;
	}
	case GPIO_PIN_8: {
		callbacks[8].call();
		break;
	}
	case GPIO_PIN_9: {
		callbacks[9].call();
		break;
	}
	case GPIO_PIN_10: {
		callbacks[10].call();
		break;
	}
	case GPIO_PIN_11: {
		callbacks[11].call();
		break;
	}
	case GPIO_PIN_12: {
		callbacks[12].call();
		break;
	}
	case GPIO_PIN_13: {
		callbacks[13].call();
		break;
	}
	case GPIO_PIN_14: {
		callbacks[14].call();
		break;
	}
	case GPIO_PIN_15: {
		callbacks[15].call();
		break;
	}
	}
}


/* ========================================================================= */
void core_utils_GPIO::set() {
	HAL_GPIO_WritePin(GPIOx, pin, GPIO_PIN_SET);
}

void core_utils_GPIO::reset() {
	HAL_GPIO_WritePin(GPIOx, pin, GPIO_PIN_RESET);
}

void core_utils_GPIO::registerInterrupt(core_utils_gpio_interrupt_id callback_id,
		core_utils_Callback<void, void> callback) {
	(void) callback_id;
	core_utils_gpio_registerExtiCallback(this->pin, callback);
}

void core_utils_GPIO::registerInterrupt(core_utils_Callback<void, void> callback) {
	core_utils_gpio_registerExtiCallback(this->pin, callback);
}

void core_utils_GPIO::registerInterrupt(void (*function)(void)) {
	core_utils_gpio_registerExtiCallback(this->pin, function);
}

static uint32_t core_utils_gpio_pull(core_utils_gpio_pull_t pull) {
	switch (pull) {
	case CORE_UTILS_GPIO_PULLUP: return GPIO_PULLUP;
	case CORE_UTILS_GPIO_PULLDOWN: return GPIO_PULLDOWN;
	default: return GPIO_NOPULL;
	}
}

void core_utils_GPIO::configureOutput(uint8_t initial_value, bool open_drain) {
	core_utils_gpio_enableClock(this->GPIOx);
	this->write(initial_value);
	GPIO_InitTypeDef init = { 0 };
	init.Pin = this->pin;
	init.Mode = open_drain ? GPIO_MODE_OUTPUT_OD : GPIO_MODE_OUTPUT_PP;
	init.Pull = GPIO_NOPULL;
	init.Speed = GPIO_SPEED_FREQ_LOW;
	HAL_GPIO_Init(this->GPIOx, &init);
}

void core_utils_GPIO::configureInput(core_utils_gpio_pull_t pull) {
	core_utils_gpio_enableClock(this->GPIOx);
	GPIO_InitTypeDef init = { 0 };
	init.Pin = this->pin;
	init.Mode = GPIO_MODE_INPUT;
	init.Pull = core_utils_gpio_pull(pull);
	HAL_GPIO_Init(this->GPIOx, &init);
}

void core_utils_GPIO::configureInterrupt(core_utils_gpio_edge_t edge, core_utils_gpio_pull_t pull, uint8_t priority) {
	core_utils_gpio_enableClock(this->GPIOx);
	GPIO_InitTypeDef init = { 0 };
	init.Pin = this->pin;
	switch (edge) {
	case CORE_UTILS_GPIO_EDGE_RISING: init.Mode = GPIO_MODE_IT_RISING; break;
	case CORE_UTILS_GPIO_EDGE_FALLING: init.Mode = GPIO_MODE_IT_FALLING; break;
	default: init.Mode = GPIO_MODE_IT_RISING_FALLING; break;
	}
	init.Pull = core_utils_gpio_pull(pull);
	HAL_GPIO_Init(this->GPIOx, &init);
	IRQn_Type irq = core_utils_gpio_extiIrq(this->pin);
	HAL_NVIC_SetPriority(irq, priority, 0);
	HAL_NVIC_EnableIRQ(irq);
}

static void core_utils_gpio_enableClock(GPIO_TypeDef *GPIOx) {
#ifdef GPIOA
	if (GPIOx == GPIOA) { __HAL_RCC_GPIOA_CLK_ENABLE(); return; }
#endif
#ifdef GPIOB
	if (GPIOx == GPIOB) { __HAL_RCC_GPIOB_CLK_ENABLE(); return; }
#endif
#ifdef GPIOC
	if (GPIOx == GPIOC) { __HAL_RCC_GPIOC_CLK_ENABLE(); return; }
#endif
#ifdef GPIOD
	if (GPIOx == GPIOD) { __HAL_RCC_GPIOD_CLK_ENABLE(); return; }
#endif
#ifdef GPIOE
	if (GPIOx == GPIOE) { __HAL_RCC_GPIOE_CLK_ENABLE(); return; }
#endif
#ifdef GPIOF
	if (GPIOx == GPIOF) { __HAL_RCC_GPIOF_CLK_ENABLE(); return; }
#endif
#ifdef GPIOG
	if (GPIOx == GPIOG) { __HAL_RCC_GPIOG_CLK_ENABLE(); return; }
#endif
}

static IRQn_Type core_utils_gpio_extiIrq(uint16_t pin) {
	switch (pin) {
	case GPIO_PIN_0: return EXTI0_IRQn;
	case GPIO_PIN_1: return EXTI1_IRQn;
	case GPIO_PIN_2: return EXTI2_IRQn;
	case GPIO_PIN_3: return EXTI3_IRQn;
	case GPIO_PIN_4: return EXTI4_IRQn;
	case GPIO_PIN_5: case GPIO_PIN_6: case GPIO_PIN_7: case GPIO_PIN_8: case GPIO_PIN_9:
		return EXTI9_5_IRQn;
	default:
		return EXTI15_10_IRQn;
	}
}
