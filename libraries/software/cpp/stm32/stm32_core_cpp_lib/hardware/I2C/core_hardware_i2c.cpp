/*
 * core_hardware_i2c.cpp
 */

#include "core_hardware_i2c.h"

#ifdef HAL_I2C_MODULE_ENABLED

core_hardware_I2C::core_hardware_I2C() {
}

void core_hardware_I2C::init(core_hardware_i2c_config_t config) {
	this->config = config;
	if (this->config.timeout_ms == 0) this->config.timeout_ms = 20;
#if CORE_CONFIG_USE_RTOS
	if (this->_mutex == NULL) {
		const osMutexAttr_t attr = { .name = "i2c", .attr_bits = osMutexRecursive, .cb_mem = NULL, .cb_size = 0 };
		this->_mutex = osMutexNew(&attr);
	}
#endif
}

void core_hardware_I2C::init(I2C_HandleTypeDef *hi2c, uint32_t timeout_ms) {
	core_hardware_i2c_config_t c = { .hi2c = hi2c, .timeout_ms = timeout_ms };
	this->init(c);
}

void core_hardware_I2C::lock() {
#if CORE_CONFIG_USE_RTOS
	if (this->_mutex != NULL && osKernelGetState() == osKernelRunning) {
		osMutexAcquire(this->_mutex, osWaitForever);
	}
#endif
}

void core_hardware_I2C::unlock() {
#if CORE_CONFIG_USE_RTOS
	if (this->_mutex != NULL && osKernelGetState() == osKernelRunning) {
		osMutexRelease(this->_mutex);
	}
#endif
}

bool core_hardware_I2C::_check(HAL_StatusTypeDef status) {
	if (status == HAL_OK) {
		return true;
	}
	this->error_count++;
	if (status == HAL_BUSY || status == HAL_TIMEOUT) {
		this->recover();
	}
	return false;
}

void core_hardware_I2C::recover() {
	HAL_I2C_DeInit(this->config.hi2c);
	HAL_I2C_Init(this->config.hi2c);
}

bool core_hardware_I2C::isDeviceReady(uint8_t address) {
	this->lock();
	HAL_StatusTypeDef s = HAL_I2C_IsDeviceReady(this->config.hi2c, address << 1, 2, this->config.timeout_ms);
	this->unlock();
	return s == HAL_OK;
}

uint8_t core_hardware_I2C::scan(uint8_t *found, uint8_t max_found) {
	uint8_t n = 0;
	for (uint8_t a = 0x08; a < 0x78 && n < max_found; a++) {
		if (this->isDeviceReady(a)) {
			found[n++] = a;
		}
	}
	return n;
}

bool core_hardware_I2C::write(uint8_t address, const uint8_t *data, uint16_t len) {
	this->lock();
	bool ok = this->_check(HAL_I2C_Master_Transmit(this->config.hi2c, address << 1, (uint8_t*) data, len, this->config.timeout_ms));
	this->unlock();
	return ok;
}

bool core_hardware_I2C::read(uint8_t address, uint8_t *data, uint16_t len) {
	this->lock();
	bool ok = this->_check(HAL_I2C_Master_Receive(this->config.hi2c, address << 1, data, len, this->config.timeout_ms));
	this->unlock();
	return ok;
}

bool core_hardware_I2C::writeRegister(uint8_t address, uint8_t reg, uint8_t value) {
	return this->writeRegisters(address, reg, &value, 1);
}

bool core_hardware_I2C::writeRegisters(uint8_t address, uint8_t reg, const uint8_t *data, uint16_t len) {
	this->lock();
	bool ok = this->_check(HAL_I2C_Mem_Write(this->config.hi2c, address << 1, reg, I2C_MEMADD_SIZE_8BIT, (uint8_t*) data, len, this->config.timeout_ms));
	this->unlock();
	return ok;
}

bool core_hardware_I2C::readRegister(uint8_t address, uint8_t reg, uint8_t *value) {
	return this->readRegisters(address, reg, value, 1);
}

bool core_hardware_I2C::readRegisters(uint8_t address, uint8_t reg, uint8_t *data, uint16_t len) {
	this->lock();
	bool ok = this->_check(HAL_I2C_Mem_Read(this->config.hi2c, address << 1, reg, I2C_MEMADD_SIZE_8BIT, data, len, this->config.timeout_ms));
	this->unlock();
	return ok;
}

bool core_hardware_I2C::writeRegisters16(uint8_t address, uint16_t reg, const uint8_t *data, uint16_t len) {
	this->lock();
	bool ok = this->_check(HAL_I2C_Mem_Write(this->config.hi2c, address << 1, reg, I2C_MEMADD_SIZE_16BIT, (uint8_t*) data, len, this->config.timeout_ms));
	this->unlock();
	return ok;
}

bool core_hardware_I2C::readRegisters16(uint8_t address, uint16_t reg, uint8_t *data, uint16_t len) {
	this->lock();
	bool ok = this->_check(HAL_I2C_Mem_Read(this->config.hi2c, address << 1, reg, I2C_MEMADD_SIZE_16BIT, data, len, this->config.timeout_ms));
	this->unlock();
	return ok;
}

#endif /* HAL_I2C_MODULE_ENABLED */
