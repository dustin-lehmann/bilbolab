/*
 * encoder.cpp
 */

#include "encoder.h"
#include <math.h>

#ifdef HAL_TIM_MODULE_ENABLED

Encoder::Encoder() {
}

void Encoder::init(encoder_config_t config) {
	this->config = config;
	if (this->config.direction == 0) this->config.direction = 1;
	if (this->config.counts_per_rev <= 0.0f) this->config.counts_per_rev = 1.0f;
}

void Encoder::start() {
	HAL_TIM_Encoder_Start(this->config.htim, TIM_CHANNEL_ALL);
	this->reset();
	this->_running = true;
}

void Encoder::stop() {
	HAL_TIM_Encoder_Stop(this->config.htim, TIM_CHANNEL_ALL);
	this->_running = false;
}

void Encoder::reset() {
	__HAL_TIM_SET_COUNTER(this->config.htim, 0);
	this->_last_cnt = 0;
	this->_count = 0;
	this->_angle = 0.0f;
	this->_velocity = 0.0f;
}

void Encoder::update(float dt) {
	uint32_t cnt = __HAL_TIM_GET_COUNTER(this->config.htim);
	int32_t delta;
	if (IS_TIM_32B_COUNTER_INSTANCE(this->config.htim->Instance)) {
		delta = (int32_t) (cnt - this->_last_cnt);
	} else {
		delta = (int16_t) ((uint16_t) cnt - (uint16_t) this->_last_cnt);
	}
	this->_last_cnt = cnt;
	delta *= this->config.direction;
	this->_count += delta;

	float d_angle = (float) delta / this->config.counts_per_rev * 2.0f * (float) M_PI;
	this->_angle += d_angle;
	if (dt > 0.0f) {
		float v_raw = d_angle / dt;
		float a = this->config.velocity_filter;
		if (a > 0.0f && a < 1.0f) {
			this->_velocity = a * this->_velocity + (1.0f - a) * v_raw;
		} else {
			this->_velocity = v_raw;
		}
	}
}

int32_t Encoder::getCount() {
	return this->_count;
}

float Encoder::getAngle() {
	return this->_angle;
}

float Encoder::getRevolutions() {
	return this->_angle / (2.0f * (float) M_PI);
}

float Encoder::getVelocity() {
	return this->_velocity;
}

#endif /* HAL_TIM_MODULE_ENABLED */
