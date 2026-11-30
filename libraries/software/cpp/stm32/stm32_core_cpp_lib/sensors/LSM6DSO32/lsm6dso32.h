/*
 * lsm6dso32.h
 *
 *  ST LSM6DSO32 / LSM6DSOX 6-axis IMU on SPI (4-wire, mode 3).
 *  update() reads gyro and accelerometer in one burst; results are in rad/s and m/s^2.
 */

#ifndef SENSORS_LSM6DSO32_LSM6DSO32_H_
#define SENSORS_LSM6DSO32_LSM6DSO32_H_

#include "../../core_includes.h"

#ifdef HAL_SPI_MODULE_ENABLED

typedef enum lsm6dso32_acc_range_t : uint8_t {
	LSM6DSO32_ACC_4G = 0b00,
	LSM6DSO32_ACC_32G = 0b01,
	LSM6DSO32_ACC_8G = 0b10,
	LSM6DSO32_ACC_16G = 0b11,
} lsm6dso32_acc_range_t;

typedef enum lsm6dso32_gyr_range_t : uint8_t {
	LSM6DSO32_GYR_125DPS = 0,
	LSM6DSO32_GYR_250DPS = 1,
	LSM6DSO32_GYR_500DPS = 2,
	LSM6DSO32_GYR_1000DPS = 3,
	LSM6DSO32_GYR_2000DPS = 4,
} lsm6dso32_gyr_range_t;

typedef enum lsm6dso32_odr_t : uint8_t {
	LSM6DSO32_ODR_12_5HZ = 0x1,
	LSM6DSO32_ODR_26HZ = 0x2,
	LSM6DSO32_ODR_52HZ = 0x3,
	LSM6DSO32_ODR_104HZ = 0x4,
	LSM6DSO32_ODR_208HZ = 0x5,
	LSM6DSO32_ODR_416HZ = 0x6,
	LSM6DSO32_ODR_833HZ = 0x7,
	LSM6DSO32_ODR_1660HZ = 0x8,
} lsm6dso32_odr_t;

typedef struct lsm6dso32_config_t {
	SPI_HandleTypeDef *hspi;
	GPIO_TypeDef *cs_port;
	uint16_t cs_pin;
	lsm6dso32_acc_range_t acc_range;
	lsm6dso32_gyr_range_t gyr_range;
	lsm6dso32_odr_t odr;
} lsm6dso32_config_t;

typedef struct lsm6dso32_vector_t {
	float x;
	float y;
	float z;
} lsm6dso32_vector_t;

typedef struct lsm6dso32_raw_t {
	int16_t x;
	int16_t y;
	int16_t z;
} lsm6dso32_raw_t;

class LSM6DSO32 {
public:
	LSM6DSO32();
	bool init(lsm6dso32_config_t config);
	bool check();                       // WHO_AM_I == 0x6C
	void update();                      // read gyro + acc
	void calibrateGyroOffset(uint16_t samples = 200, uint32_t delay_ms = 5);  // robot must be at rest

	uint8_t readRegister(uint8_t reg);
	void writeRegister(uint8_t reg, uint8_t value);
	void readRegisters(uint8_t reg, uint8_t *data, uint16_t len);

	lsm6dso32_config_t config;
	lsm6dso32_vector_t acc = { 0 };     // m/s^2
	lsm6dso32_vector_t gyr = { 0 };     // rad/s, gyro offset removed
	lsm6dso32_raw_t acc_raw = { 0 };
	lsm6dso32_raw_t gyr_raw = { 0 };
	lsm6dso32_vector_t gyr_offset = { 0 };  // rad/s
	float temperature = 0.0f;           // degC
	bool initialized = false;
	uint8_t last_whoami = 0;            // raw WHO_AM_I byte of the last check(), for diagnostics

	static constexpr uint8_t WHO_AM_I_VALUE = 0x6C;

private:
	float _acc_scale = 0.0f;  // m/s^2 per LSB
	float _gyr_scale = 0.0f;  // rad/s per LSB
	void _csLow();
	void _csHigh();
};

#endif /* HAL_SPI_MODULE_ENABLED */
#endif /* SENSORS_LSM6DSO32_LSM6DSO32_H_ */
