/*
 * ina219.cpp
 */

#include "ina219.h"

#ifdef HAL_I2C_MODULE_ENABLED

#define INA219_REG_CONFIG   0x00
#define INA219_REG_SHUNT    0x01
#define INA219_REG_BUS      0x02
#define INA219_REG_POWER    0x03
#define INA219_REG_CURRENT  0x04
#define INA219_REG_CALIB    0x05

INA219::INA219() {
}

bool INA219::_readRegister(uint8_t reg, uint16_t *value) {
	uint8_t buf[2];
	if (!this->config.i2c->readRegisters(this->config.address, reg, buf, 2)) {
		return false;
	}
	*value = (uint16_t) ((buf[0] << 8) | buf[1]);
	return true;
}

bool INA219::_writeRegister(uint8_t reg, uint16_t value) {
	uint8_t buf[2] = { (uint8_t) (value >> 8), (uint8_t) (value & 0xFF) };
	return this->config.i2c->writeRegisters(this->config.address, reg, buf, 2);
}

bool INA219::check() {
	uint16_t cfg;
	return this->_readRegister(INA219_REG_CONFIG, &cfg);
}

bool INA219::init(ina219_config_t config) {
	this->config = config;
	if (this->config.address == 0) this->config.address = 0x40;
	if (this->config.shunt_resistance <= 0.0f) this->config.shunt_resistance = 0.005f;

	// PGA gain from the wanted current range
	float v_max = this->config.max_current * this->config.shunt_resistance;
	uint16_t pga;
	if (v_max <= 0.040f) pga = 0;        // +-40 mV
	else if (v_max <= 0.080f) pga = 1;   // +-80 mV
	else if (v_max <= 0.160f) pga = 2;   // +-160 mV
	else pga = 3;                        // +-320 mV

	// BRNG = 32 V, bus and shunt ADC 12 bit with 16 samples averaged (8.5 ms), continuous mode
	uint16_t cfg = (uint16_t) ((1 << 13) | (pga << 11) | (0b1101 << 7) | (0b1101 << 3) | 0b111);
	if (!this->_writeRegister(INA219_REG_CONFIG, cfg)) {
		this->initialized = false;
		return false;
	}
	uint16_t readback = 0;
	this->initialized = this->_readRegister(INA219_REG_CONFIG, &readback) && (readback == cfg);
	return this->initialized;
}

bool INA219::update() {
	if (!this->initialized) {
		return false;
	}
	uint16_t shunt_raw, bus_raw;
	if (!this->_readRegister(INA219_REG_SHUNT, &shunt_raw)) return false;
	if (!this->_readRegister(INA219_REG_BUS, &bus_raw)) return false;
	this->shunt_voltage = (float) ((int16_t) shunt_raw) * 10e-6f;  // 10 uV / LSB
	this->bus_voltage = (float) (bus_raw >> 3) * 4e-3f;            // 4 mV / LSB
	this->current = this->shunt_voltage / this->config.shunt_resistance;
	this->power = this->bus_voltage * this->current;
	return true;
}

#endif /* HAL_I2C_MODULE_ENABLED */
