/*
 * lsm6dso32.cpp
 */

#include "lsm6dso32.h"
#include "../../utils/core_utils.h"
#include <math.h>

#ifdef HAL_SPI_MODULE_ENABLED

#define LSM6_REG_WHO_AM_I   0x0F
#define LSM6_REG_CTRL1_XL   0x10
#define LSM6_REG_CTRL2_G    0x11
#define LSM6_REG_CTRL3_C    0x12
#define LSM6_REG_CTRL4_C    0x13
#define LSM6_REG_CTRL6_C    0x15
#define LSM6_REG_OUT_TEMP_L 0x20
#define LSM6_REG_OUTX_L_G   0x22
#define LSM6_REG_OUTX_L_A   0x28

#define LSM6_SPI_READ       0x80
#define LSM6_SPI_TIMEOUT    10

LSM6DSO32::LSM6DSO32() {
}

void LSM6DSO32::_csLow() {
	HAL_GPIO_WritePin(this->config.cs_port, this->config.cs_pin, GPIO_PIN_RESET);
}

void LSM6DSO32::_csHigh() {
	HAL_GPIO_WritePin(this->config.cs_port, this->config.cs_pin, GPIO_PIN_SET);
}

uint8_t LSM6DSO32::readRegister(uint8_t reg) {
	uint8_t value = 0;
	this->readRegisters(reg, &value, 1);
	return value;
}

void LSM6DSO32::readRegisters(uint8_t reg, uint8_t *data, uint16_t len) {
	uint8_t cmd = reg | LSM6_SPI_READ;
	this->_csLow();
	HAL_SPI_Transmit(this->config.hspi, &cmd, 1, LSM6_SPI_TIMEOUT);
	HAL_SPI_Receive(this->config.hspi, data, len, LSM6_SPI_TIMEOUT);
	this->_csHigh();
}

void LSM6DSO32::writeRegister(uint8_t reg, uint8_t value) {
	uint8_t buf[2] = { (uint8_t) (reg & 0x7F), value };
	this->_csLow();
	HAL_SPI_Transmit(this->config.hspi, buf, 2, LSM6_SPI_TIMEOUT);
	this->_csHigh();
}

bool LSM6DSO32::check() {
	this->last_whoami = this->readRegister(LSM6_REG_WHO_AM_I);
	return this->last_whoami == WHO_AM_I_VALUE;
}

bool LSM6DSO32::init(lsm6dso32_config_t config) {
	this->config = config;
	this->_csHigh();
	delay(10);

	if (!this->check()) {
		this->initialized = false;
		return false;
	}

	// software reset, then block data update + register auto-increment
	this->writeRegister(LSM6_REG_CTRL3_C, 0x01);
	delay(20);
	this->writeRegister(LSM6_REG_CTRL3_C, 0x44);
	// disable the I2C interface (the pins are not connected on our boards)
	this->writeRegister(LSM6_REG_CTRL4_C, 0x04);

	uint8_t odr = ((uint8_t) this->config.odr) & 0x0F;
	this->writeRegister(LSM6_REG_CTRL1_XL, (uint8_t) ((odr << 4) | (((uint8_t) this->config.acc_range & 0x03) << 2)));

	uint8_t ctrl2 = (uint8_t) (odr << 4);
	switch (this->config.gyr_range) {
	case LSM6DSO32_GYR_125DPS:  ctrl2 |= 0x02; this->_gyr_scale = 4.375e-3f; break;
	case LSM6DSO32_GYR_250DPS:  ctrl2 |= (0 << 2); this->_gyr_scale = 8.75e-3f; break;
	case LSM6DSO32_GYR_500DPS:  ctrl2 |= (1 << 2); this->_gyr_scale = 17.5e-3f; break;
	case LSM6DSO32_GYR_1000DPS: ctrl2 |= (2 << 2); this->_gyr_scale = 35.0e-3f; break;
	case LSM6DSO32_GYR_2000DPS: ctrl2 |= (3 << 2); this->_gyr_scale = 70.0e-3f; break;
	}
	this->_gyr_scale *= (float) M_PI / 180.0f;  // mdps/LSB -> rad/s per LSB
	this->writeRegister(LSM6_REG_CTRL2_G, ctrl2);

	switch (this->config.acc_range) {
	case LSM6DSO32_ACC_4G:  this->_acc_scale = 0.122e-3f; break;
	case LSM6DSO32_ACC_8G:  this->_acc_scale = 0.244e-3f; break;
	case LSM6DSO32_ACC_16G: this->_acc_scale = 0.488e-3f; break;
	case LSM6DSO32_ACC_32G: this->_acc_scale = 0.976e-3f; break;
	}
	this->_acc_scale *= 9.81f;  // mg/LSB -> m/s^2 per LSB

	delay(50);  // let the filters settle
	this->initialized = true;
	return true;
}

void LSM6DSO32::update() {
	if (!this->initialized) {
		return;
	}
	uint8_t buf[14];
	this->readRegisters(LSM6_REG_OUT_TEMP_L, buf, 14);
	int16_t temp = (int16_t) ((buf[1] << 8) | buf[0]);
	this->gyr_raw.x = (int16_t) ((buf[3] << 8) | buf[2]);
	this->gyr_raw.y = (int16_t) ((buf[5] << 8) | buf[4]);
	this->gyr_raw.z = (int16_t) ((buf[7] << 8) | buf[6]);
	this->acc_raw.x = (int16_t) ((buf[9] << 8) | buf[8]);
	this->acc_raw.y = (int16_t) ((buf[11] << 8) | buf[10]);
	this->acc_raw.z = (int16_t) ((buf[13] << 8) | buf[12]);

	this->temperature = 25.0f + (float) temp / 256.0f;
	this->gyr.x = (float) this->gyr_raw.x * this->_gyr_scale - this->gyr_offset.x;
	this->gyr.y = (float) this->gyr_raw.y * this->_gyr_scale - this->gyr_offset.y;
	this->gyr.z = (float) this->gyr_raw.z * this->_gyr_scale - this->gyr_offset.z;
	this->acc.x = (float) this->acc_raw.x * this->_acc_scale;
	this->acc.y = (float) this->acc_raw.y * this->_acc_scale;
	this->acc.z = (float) this->acc_raw.z * this->_acc_scale;
}

void LSM6DSO32::calibrateGyroOffset(uint16_t samples, uint32_t delay_ms) {
	if (!this->initialized || samples == 0) {
		return;
	}
	this->gyr_offset = { 0, 0, 0 };
	float sx = 0, sy = 0, sz = 0;
	for (uint16_t i = 0; i < samples; i++) {
		this->update();
		sx += this->gyr.x;
		sy += this->gyr.y;
		sz += this->gyr.z;
		delay(delay_ms);
	}
	this->gyr_offset.x = sx / (float) samples;
	this->gyr_offset.y = sy / (float) samples;
	this->gyr_offset.z = sz / (float) samples;
}

#endif /* HAL_SPI_MODULE_ENABLED */
