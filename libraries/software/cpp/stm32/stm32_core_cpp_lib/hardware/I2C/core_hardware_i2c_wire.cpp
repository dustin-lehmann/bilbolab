/*
 * core_hardware_i2c_wire.cpp
 */

#include "core_hardware_i2c_wire.h"

#ifdef HAL_I2C_MODULE_ENABLED

TwoWire::TwoWire() {
}

TwoWire::TwoWire(core_hardware_I2C *i2c) :
		_i2c(i2c) {
}

void TwoWire::setInterface(core_hardware_I2C *i2c) {
	this->_i2c = i2c;
}

void TwoWire::beginTransmission(uint8_t address) {
	this->_address = address;
	this->_tx_len = 0;
}

size_t TwoWire::write(uint8_t data) {
	if (this->_tx_len >= TWOWIRE_BUFFER_LENGTH) {
		return 0;
	}
	this->_tx[this->_tx_len++] = data;
	return 1;
}

size_t TwoWire::write(const uint8_t *data, size_t len) {
	size_t n = 0;
	for (size_t i = 0; i < len; i++) {
		n += this->write(data[i]);
	}
	return n;
}

uint8_t TwoWire::endTransmission(bool send_stop) {
	(void) send_stop;
	if (this->_i2c == NULL) {
		return 4;
	}
	bool ok = this->_i2c->write(this->_address, this->_tx, this->_tx_len);
	this->_tx_len = 0;
	return ok ? 0 : 4;
}

uint8_t TwoWire::requestFrom(uint8_t address, uint8_t quantity) {
	this->_rx_len = 0;
	this->_rx_idx = 0;
	if (this->_i2c == NULL || quantity > TWOWIRE_BUFFER_LENGTH) {
		return 0;
	}
	if (this->_i2c->read(address, this->_rx, quantity)) {
		this->_rx_len = quantity;
	}
	return this->_rx_len;
}

int TwoWire::available() {
	return this->_rx_len - this->_rx_idx;
}

int TwoWire::read() {
	if (this->_rx_idx >= this->_rx_len) {
		return -1;
	}
	return this->_rx[this->_rx_idx++];
}

#endif /* HAL_I2C_MODULE_ENABLED */
