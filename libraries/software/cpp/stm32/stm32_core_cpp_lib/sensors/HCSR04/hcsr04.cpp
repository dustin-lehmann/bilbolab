/*
 * hcsr04.cpp
 */

#include "hcsr04.h"
#include "../../utils/elapsedMillis.h"
#include "../../hardware/PWM/pwm.h"

#ifdef HAL_TIM_MODULE_ENABLED

static HCSR04 *instances[HCSR04_MAX_INSTANCES] = { 0 };
static uint8_t num_instances = 0;

static uint32_t channelToActive(uint32_t channel) {
	switch (channel) {
	case TIM_CHANNEL_1: return HAL_TIM_ACTIVE_CHANNEL_1;
	case TIM_CHANNEL_2: return HAL_TIM_ACTIVE_CHANNEL_2;
	case TIM_CHANNEL_3: return HAL_TIM_ACTIVE_CHANNEL_3;
	case TIM_CHANNEL_4: return HAL_TIM_ACTIVE_CHANNEL_4;
	default: return HAL_TIM_ACTIVE_CHANNEL_CLEARED;
	}
}

HCSR04::HCSR04() {
}

bool HCSR04::init(hcsr04_config_t config) {
	this->config = config;
	if (num_instances >= HCSR04_MAX_INSTANCES) {
		return false;
	}
	this->echo_active_channel = channelToActive(config.echo_channel);

	// echo channel: input capture, rising edge first
	TIM_IC_InitTypeDef ic = { 0 };
	ic.ICPolarity = TIM_INPUTCHANNELPOLARITY_RISING;
	ic.ICSelection = TIM_ICSELECTION_DIRECTTI;
	ic.ICPrescaler = TIM_ICPSC_DIV1;
	ic.ICFilter = 2;
	if (HAL_TIM_IC_ConfigChannel(config.htim, &ic, config.echo_channel) != HAL_OK) {
		return false;
	}
	// trigger channel: 10 us high pulse once per timer period
	core_hardware_PWM trigger;
	trigger.init(config.htim, config.trigger_channel);
	trigger.setPulseWidth(10);

	instances[num_instances++] = this;
	return true;
}

void HCSR04::start() {
	this->_waiting_rising = true;
	__HAL_TIM_SET_CAPTUREPOLARITY(this->config.htim, this->config.echo_channel, TIM_INPUTCHANNELPOLARITY_RISING);
	HAL_TIM_IC_Start_IT(this->config.htim, this->config.echo_channel);
	HAL_TIM_PWM_Start(this->config.htim, this->config.trigger_channel);
}

void HCSR04::stop() {
	HAL_TIM_PWM_Stop(this->config.htim, this->config.trigger_channel);
	HAL_TIM_IC_Stop_IT(this->config.htim, this->config.echo_channel);
}

void HCSR04::captureCallback(uint32_t captured) {
	if (this->_waiting_rising) {
		this->_rise = captured;
		this->_waiting_rising = false;
		__HAL_TIM_SET_CAPTUREPOLARITY(this->config.htim, this->config.echo_channel, TIM_INPUTCHANNELPOLARITY_FALLING);
		return;
	}
	uint32_t period = __HAL_TIM_GET_AUTORELOAD(this->config.htim) + 1;
	uint32_t width = (captured >= this->_rise) ? (captured - this->_rise) : (captured + period - this->_rise);
	this->_waiting_rising = true;
	__HAL_TIM_SET_CAPTUREPOLARITY(this->config.htim, this->config.echo_channel, TIM_INPUTCHANNELPOLARITY_RISING);

	this->echo_us = width;
	// 343 m/s, there and back; > 30 ms means no echo
	if (width > 100 && width < 30000) {
		this->distance = (float) width * 343.0e-6f / 2.0f;
		this->valid = true;
		this->last_update = millis();
	} else {
		this->valid = false;
	}
}

extern "C" void HAL_TIM_IC_CaptureCallback(TIM_HandleTypeDef *htim) {
	for (uint8_t i = 0; i < num_instances; i++) {
		HCSR04 *s = instances[i];
		if (s->config.htim == htim && htim->Channel == s->echo_active_channel) {
			s->captureCallback(HAL_TIM_ReadCapturedValue(htim, s->config.echo_channel));
		}
	}
}

#endif /* HAL_TIM_MODULE_ENABLED */
