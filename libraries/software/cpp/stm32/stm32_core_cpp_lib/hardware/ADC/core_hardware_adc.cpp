/*
 * core_hardware_adc.cpp
 */

#include "core_hardware_adc.h"

#ifdef HAL_ADC_MODULE_ENABLED

core_hardware_ADC::core_hardware_ADC() {
}

void core_hardware_ADC::init(ADC_HandleTypeDef *hadc, float vref) {
	this->hadc = hadc;
	this->vref = vref;
#if CORE_CONFIG_USE_RTOS
	if (this->_mutex == NULL) {
		this->_mutex = osMutexNew(NULL);
	}
#endif
#if defined(CORE_CONFIG_MCU_STM32H7)
	HAL_ADCEx_Calibration_Start(hadc, ADC_CALIB_OFFSET, ADC_SINGLE_ENDED);
#elif defined(CORE_CONFIG_MCU_STM32F4)
	// no calibration on F4
#else
	HAL_ADCEx_Calibration_Start(hadc, ADC_SINGLE_ENDED);
#endif
}

uint16_t core_hardware_ADC::read(uint32_t channel, uint32_t sampling_time) {
	if (this->hadc == NULL) {
		return 0;
	}
#if CORE_CONFIG_USE_RTOS
	bool locked = (this->_mutex != NULL) && (osKernelGetState() == osKernelRunning);
	if (locked) osMutexAcquire(this->_mutex, osWaitForever);
#endif
	ADC_ChannelConfTypeDef cfg = { 0 };
	cfg.Channel = channel;
	cfg.Rank = ADC_REGULAR_RANK_1;
	cfg.SamplingTime = sampling_time;
#if !defined(CORE_CONFIG_MCU_STM32F4)
	cfg.SingleDiff = ADC_SINGLE_ENDED;
	cfg.OffsetNumber = ADC_OFFSET_NONE;
	cfg.Offset = 0;
#endif
	uint16_t value = 0;
	if (HAL_ADC_ConfigChannel(this->hadc, &cfg) == HAL_OK) {
		HAL_ADC_Start(this->hadc);
		if (HAL_ADC_PollForConversion(this->hadc, 10) == HAL_OK) {
			value = (uint16_t) HAL_ADC_GetValue(this->hadc);
		}
		HAL_ADC_Stop(this->hadc);
	}
#if CORE_CONFIG_USE_RTOS
	if (locked) osMutexRelease(this->_mutex);
#endif
	return value;
}

float core_hardware_ADC::readVoltage(uint32_t channel, uint32_t sampling_time) {
	return (float) this->read(channel, sampling_time) * this->vref / (float) this->max_value;
}

core_hardware_AnalogInput::core_hardware_AnalogInput() {
}

void core_hardware_AnalogInput::init(core_hardware_ADC *adc, uint32_t channel) {
	this->adc = adc;
	this->channel = channel;
}

uint16_t core_hardware_AnalogInput::readRaw() {
	return this->adc ? this->adc->read(this->channel) : 0;
}

float core_hardware_AnalogInput::read() {
	return this->adc ? this->adc->readVoltage(this->channel) : 0.0f;
}

#endif /* HAL_ADC_MODULE_ENABLED */
