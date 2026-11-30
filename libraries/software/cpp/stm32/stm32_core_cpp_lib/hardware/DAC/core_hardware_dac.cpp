/*
 * core_hardware_dac.cpp
 */

#include "core_hardware_dac.h"

#ifdef HAL_DAC_MODULE_ENABLED

core_hardware_AnalogOutput::core_hardware_AnalogOutput() {
}

void core_hardware_AnalogOutput::init(DAC_HandleTypeDef *hdac, uint32_t channel, float vref) {
	this->hdac = hdac;
	this->channel = channel;
	this->vref = vref;
}

void core_hardware_AnalogOutput::start() {
	HAL_DAC_Start(this->hdac, this->channel);
}

void core_hardware_AnalogOutput::stop() {
	HAL_DAC_Stop(this->hdac, this->channel);
}

void core_hardware_AnalogOutput::setRaw(uint16_t value) {
	if (value > 4095) value = 4095;
	HAL_DAC_SetValue(this->hdac, this->channel, DAC_ALIGN_12B_R, value);
}

void core_hardware_AnalogOutput::setVoltage(float volts) {
	if (volts < 0.0f) volts = 0.0f;
	if (volts > this->vref) volts = this->vref;
	this->setRaw((uint16_t) (volts / this->vref * 4095.0f + 0.5f));
}

#endif /* HAL_DAC_MODULE_ENABLED */
