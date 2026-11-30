/*
 * ina219.h
 *
 *  TI INA219 bus voltage / shunt current monitor on I2C. The current is computed
 *  from the shunt voltage and the known shunt resistance (no calibration register).
 */

#ifndef SENSORS_INA219_INA219_H_
#define SENSORS_INA219_INA219_H_

#include "../../hardware/I2C/core_hardware_i2c.h"

#ifdef HAL_I2C_MODULE_ENABLED

typedef struct ina219_config_t {
	core_hardware_I2C *i2c;
	uint8_t address;         // 7-bit, 0x40 with A0 = A1 = GND
	float shunt_resistance;  // ohm
	float max_current;       // A, selects the PGA range: 1 A -> 40 mV, 2 A -> 80 mV, 4 A -> 160 mV, else 320 mV (with 5 mOhm: x 8 A each)
} ina219_config_t;

class INA219 {
public:
	INA219();
	bool init(ina219_config_t config);
	bool check();
	bool update();

	ina219_config_t config;
	float bus_voltage = 0.0f;    // V (load side)
	float shunt_voltage = 0.0f;  // V
	float current = 0.0f;        // A, positive = discharging (current from IN+ to IN-)
	float power = 0.0f;          // W
	bool initialized = false;

private:
	bool _readRegister(uint8_t reg, uint16_t *value);
	bool _writeRegister(uint8_t reg, uint16_t value);
};

#endif /* HAL_I2C_MODULE_ENABLED */
#endif /* SENSORS_INA219_INA219_H_ */
