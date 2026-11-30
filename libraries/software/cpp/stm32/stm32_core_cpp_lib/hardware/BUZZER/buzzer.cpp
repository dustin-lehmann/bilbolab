/*
 * buzzer.cpp
 */

#include "buzzer.h"
#include "../../utils/elapsedMillis.h"

#ifdef HAL_TIM_MODULE_ENABLED

core_hardware_Buzzer::core_hardware_Buzzer() {
}

void core_hardware_Buzzer::init(buzzer_config_t config) {
	this->_pwm.init(config.htim, config.channel);
}

void core_hardware_Buzzer::init(TIM_HandleTypeDef *htim, uint32_t channel) {
	this->_pwm.init(htim, channel);
}

void core_hardware_Buzzer::_toneOn(uint16_t frequency) {
	this->_pwm.setFrequency((float) frequency);
	this->_pwm.setDutyCycle(0.5f);
	this->_pwm.start();
	this->_on = true;
}

void core_hardware_Buzzer::_toneOff() {
	this->_pwm.setDutyCycle(0.0f);
	this->_pwm.stop();
	this->_on = false;
}

void core_hardware_Buzzer::beep(uint16_t frequency, uint16_t on_time_ms, uint8_t repeats) {
	buzzer_beep_t b = { .frequency = frequency, .on_time_ms = on_time_ms, .repeats = repeats };
	this->beep(b);
}

void core_hardware_Buzzer::beep(buzzer_beep_t beep) {
	if (beep.repeats == 0 || beep.on_time_ms == 0 || beep.frequency == 0) {
		return;
	}
	this->_pattern = beep;
	this->_remaining = beep.repeats;
	this->_active = true;
	this->_phase_start = millis();
	this->_toneOn(beep.frequency);
}

void core_hardware_Buzzer::tone(uint16_t frequency) {
	this->_active = false;
	this->_toneOn(frequency);
}

void core_hardware_Buzzer::stop() {
	this->_active = false;
	this->_remaining = 0;
	this->_toneOff();
}

bool core_hardware_Buzzer::isActive() {
	return this->_active || this->_on;
}

void core_hardware_Buzzer::update() {
	if (!this->_active) {
		return;
	}
	uint32_t now = millis();
	if (now - this->_phase_start < this->_pattern.on_time_ms) {
		return;
	}
	this->_phase_start = now;
	if (this->_on) {
		this->_toneOff();
		this->_remaining--;
		if (this->_remaining == 0) {
			this->_active = false;
		}
	} else {
		this->_toneOn(this->_pattern.frequency);
	}
}

#endif /* HAL_TIM_MODULE_ENABLED */
