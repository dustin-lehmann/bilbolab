/*
 * core_hardware_i2c_wire.h
 *
 *  Minimal Arduino "TwoWire" look-alike on top of core_hardware_I2C, so that
 *  drivers written for Arduino (e.g. the Pololu VL53L1X driver) can be used unchanged.
 *  One transaction is buffered (32 bytes) and sent as a whole in endTransmission().
 */

#ifndef HARDWARE_I2C_CORE_HARDWARE_I2C_WIRE_H_
#define HARDWARE_I2C_CORE_HARDWARE_I2C_WIRE_H_

#include "core_hardware_i2c.h"

#ifdef HAL_I2C_MODULE_ENABLED

#define TWOWIRE_BUFFER_LENGTH 32

class TwoWire {
public:
	TwoWire();
	explicit TwoWire(core_hardware_I2C *i2c);
	void setInterface(core_hardware_I2C *i2c);

	void beginTransmission(uint8_t address);
	size_t write(uint8_t data);
	size_t write(const uint8_t *data, size_t len);
	uint8_t endTransmission(bool send_stop = true);  // 0 = success, 4 = error (Arduino convention)
	uint8_t requestFrom(uint8_t address, uint8_t quantity);
	int available();
	int read();

private:
	core_hardware_I2C *_i2c = NULL;
	uint8_t _address = 0;
	uint8_t _tx[TWOWIRE_BUFFER_LENGTH];
	uint8_t _tx_len = 0;
	uint8_t _rx[TWOWIRE_BUFFER_LENGTH];
	uint8_t _rx_len = 0;
	uint8_t _rx_idx = 0;
};

#endif /* HAL_I2C_MODULE_ENABLED */
#endif /* HARDWARE_I2C_CORE_HARDWARE_I2C_WIRE_H_ */
