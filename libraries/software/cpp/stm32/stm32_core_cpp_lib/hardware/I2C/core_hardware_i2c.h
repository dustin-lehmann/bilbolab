/*
 * core_hardware_i2c.h
 *
 *  Blocking I2C master helper around a CubeMX-initialised I2C peripheral.
 *  One instance per bus; it is mutex-protected under RTOS so several drivers
 *  (and tasks) can share the bus. Addresses are 7-bit.
 */

#ifndef HARDWARE_I2C_CORE_HARDWARE_I2C_H_
#define HARDWARE_I2C_CORE_HARDWARE_I2C_H_

#include "../../core_includes.h"

#ifdef HAL_I2C_MODULE_ENABLED

typedef struct core_hardware_i2c_config_t {
	I2C_HandleTypeDef *hi2c;
	uint32_t timeout_ms;
} core_hardware_i2c_config_t;

class core_hardware_I2C {
public:
	core_hardware_I2C();
	void init(core_hardware_i2c_config_t config);
	void init(I2C_HandleTypeDef *hi2c, uint32_t timeout_ms = 20);

	bool isDeviceReady(uint8_t address);
	uint8_t scan(uint8_t *found, uint8_t max_found);  // returns number of responding addresses

	bool write(uint8_t address, const uint8_t *data, uint16_t len);
	bool read(uint8_t address, uint8_t *data, uint16_t len);

	bool writeRegister(uint8_t address, uint8_t reg, uint8_t value);
	bool writeRegisters(uint8_t address, uint8_t reg, const uint8_t *data, uint16_t len);
	bool readRegister(uint8_t address, uint8_t reg, uint8_t *value);
	bool readRegisters(uint8_t address, uint8_t reg, uint8_t *data, uint16_t len);

	// 16-bit register addresses (e.g. VL53L1X)
	bool writeRegisters16(uint8_t address, uint16_t reg, const uint8_t *data, uint16_t len);
	bool readRegisters16(uint8_t address, uint16_t reg, uint8_t *data, uint16_t len);

	void lock();
	void unlock();
	void recover();  // re-initialises the peripheral after a bus error

	core_hardware_i2c_config_t config;
	uint32_t error_count = 0;

private:
#if CORE_CONFIG_USE_RTOS
	osMutexId_t _mutex = NULL;
#endif
	bool _check(HAL_StatusTypeDef status);
};

#endif /* HAL_I2C_MODULE_ENABLED */
#endif /* HARDWARE_I2C_CORE_HARDWARE_I2C_H_ */
