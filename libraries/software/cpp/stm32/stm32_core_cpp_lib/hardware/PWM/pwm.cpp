/*
 * pwm.cpp
 */

#include "pwm.h"

#ifdef HAL_TIM_MODULE_ENABLED

uint32_t core_hardware_timerClockFrequency(TIM_HandleTypeDef *htim) {
	TIM_TypeDef *inst = htim->Instance;
	bool apb2 = false;
#ifdef TIM1
	if (inst == TIM1) apb2 = true;
#endif
#ifdef TIM8
	if (inst == TIM8) apb2 = true;
#endif
#ifdef TIM15
	if (inst == TIM15) apb2 = true;
#endif
#ifdef TIM16
	if (inst == TIM16) apb2 = true;
#endif
#ifdef TIM17
	if (inst == TIM17) apb2 = true;
#endif
#ifdef TIM20
	if (inst == TIM20) apb2 = true;
#endif
	uint32_t pclk = apb2 ? HAL_RCC_GetPCLK2Freq() : HAL_RCC_GetPCLK1Freq();
	uint32_t hclk = HAL_RCC_GetHCLKFreq();
	// Timers are clocked with 2 x PCLK whenever the APB prescaler is not 1
	return (pclk < hclk) ? 2U * pclk : pclk;
}

core_hardware_PWM::core_hardware_PWM() {
}

void core_hardware_PWM::init(core_hardware_pwm_config_t config) {
	this->config = config;
}

void core_hardware_PWM::init(TIM_HandleTypeDef *htim, uint32_t channel) {
	this->config.htim = htim;
	this->config.channel = channel;
}

void core_hardware_PWM::start() {
	this->setDutyCycle(this->_duty);
	HAL_TIM_PWM_Start(this->config.htim, this->config.channel);
	this->_running = true;
}

void core_hardware_PWM::stop() {
	HAL_TIM_PWM_Stop(this->config.htim, this->config.channel);
	this->_running = false;
}

void core_hardware_PWM::setDutyCycle(float duty) {
	if (duty < 0.0f) duty = 0.0f;
	if (duty > 1.0f) duty = 1.0f;
	this->_duty = duty;
	uint32_t period = __HAL_TIM_GET_AUTORELOAD(this->config.htim);
	// compare == period + 1 keeps the output high for the whole period (100 %)
	uint32_t compare = (uint32_t) (duty * (float) (period + 1) + 0.5f);
	__HAL_TIM_SET_COMPARE(this->config.htim, this->config.channel, compare);
}

float core_hardware_PWM::getDutyCycle() {
	return this->_duty;
}

float core_hardware_PWM::getTickFrequency() {
	uint32_t prescaler = this->config.htim->Instance->PSC;
	return (float) core_hardware_timerClockFrequency(this->config.htim) / (float) (prescaler + 1);
}

void core_hardware_PWM::setPulseWidth(uint32_t us) {
	float ticks = (float) us * this->getTickFrequency() / 1e6f;
	uint32_t period = __HAL_TIM_GET_AUTORELOAD(this->config.htim);
	uint32_t compare = (uint32_t) (ticks + 0.5f);
	if (compare > period + 1) compare = period + 1;
	this->_duty = (float) compare / (float) (period + 1);
	__HAL_TIM_SET_COMPARE(this->config.htim, this->config.channel, compare);
}

void core_hardware_PWM::setFrequency(float frequency) {
	if (frequency <= 0.0f) return;
	float tick = this->getTickFrequency();
	uint32_t period = (uint32_t) (tick / frequency + 0.5f);
	if (period < 2) period = 2;
	__HAL_TIM_SET_AUTORELOAD(this->config.htim, period - 1);
	this->setDutyCycle(this->_duty);
}

float core_hardware_PWM::getFrequency() {
	uint32_t period = __HAL_TIM_GET_AUTORELOAD(this->config.htim);
	return this->getTickFrequency() / (float) (period + 1);
}

#endif /* HAL_TIM_MODULE_ENABLED */
