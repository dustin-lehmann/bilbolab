/*
 * core_hardware_dac.h
 *
 *  One DAC output channel (analog output 0 ... vref).
 */

#ifndef HARDWARE_DAC_CORE_HARDWARE_DAC_H_
#define HARDWARE_DAC_CORE_HARDWARE_DAC_H_

#include "../../core_includes.h"

#ifdef HAL_DAC_MODULE_ENABLED

class core_hardware_AnalogOutput {
public:
	core_hardware_AnalogOutput();
	void init(DAC_HandleTypeDef *hdac, uint32_t channel, float vref = 3.3f);
	void start();
	void stop();
	void setRaw(uint16_t value);   // 0 ... 4095
	void setVoltage(float volts);  // 0 ... vref

	DAC_HandleTypeDef *hdac = NULL;
	uint32_t channel = 0;
	float vref = 3.3f;
};

#endif /* HAL_DAC_MODULE_ENABLED */
#endif /* HARDWARE_DAC_CORE_HARDWARE_DAC_H_ */
