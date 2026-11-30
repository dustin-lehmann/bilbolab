/*
 * core_hardware_adc.h
 *
 *  Polled single conversions on an ADC that CubeMX initialised (any channel, any order).
 *  core_hardware_ADC wraps one ADC peripheral (shared, mutex-protected under RTOS),
 *  core_hardware_AnalogInput is one channel of it.
 */

#ifndef HARDWARE_ADC_CORE_HARDWARE_ADC_H_
#define HARDWARE_ADC_CORE_HARDWARE_ADC_H_

#include "../../core_includes.h"

#ifdef HAL_ADC_MODULE_ENABLED

#if defined(CORE_CONFIG_MCU_STM32H7)
#define CORE_HARDWARE_ADC_DEFAULT_SAMPLINGTIME ADC_SAMPLETIME_64CYCLES_5
#elif defined(CORE_CONFIG_MCU_STM32F4)
#define CORE_HARDWARE_ADC_DEFAULT_SAMPLINGTIME ADC_SAMPLETIME_56CYCLES
#else
#define CORE_HARDWARE_ADC_DEFAULT_SAMPLINGTIME ADC_SAMPLETIME_47CYCLES_5
#endif

class core_hardware_ADC {
public:
	core_hardware_ADC();
	void init(ADC_HandleTypeDef *hadc, float vref = 3.3f);
	uint16_t read(uint32_t channel, uint32_t sampling_time = CORE_HARDWARE_ADC_DEFAULT_SAMPLINGTIME);
	float readVoltage(uint32_t channel, uint32_t sampling_time = CORE_HARDWARE_ADC_DEFAULT_SAMPLINGTIME);

	ADC_HandleTypeDef *hadc = NULL;
	float vref = 3.3f;
	uint16_t max_value = 4095;

private:
#if CORE_CONFIG_USE_RTOS
	osMutexId_t _mutex = NULL;
#endif
};

class core_hardware_AnalogInput {
public:
	core_hardware_AnalogInput();
	void init(core_hardware_ADC *adc, uint32_t channel);
	uint16_t readRaw();
	float read();  // volts

	core_hardware_ADC *adc = NULL;
	uint32_t channel = 0;
};

#endif /* HAL_ADC_MODULE_ENABLED */
#endif /* HARDWARE_ADC_CORE_HARDWARE_ADC_H_ */
