/*
 * encoder.h
 *
 *  Quadrature encoder on a timer in encoder mode (CubeMX: Combined Channels -> Encoder Mode).
 *  update(dt) must be called at a fixed rate; it accumulates the counter (handles the 16-bit
 *  wrap) and computes angle and angular velocity of the output shaft.
 */

#ifndef HARDWARE_ENCODER_ENCODER_H_
#define HARDWARE_ENCODER_ENCODER_H_

#include "../../core_includes.h"

#ifdef HAL_TIM_MODULE_ENABLED

typedef struct encoder_config_t {
	TIM_HandleTypeDef *htim;
	float counts_per_rev;   // counter increments per revolution of the output shaft (x4 decoding)
	int8_t direction;       // +1 or -1 to make "forward" positive
	float velocity_filter;  // 0 = none, 0 < a < 1: v = a * v_old + (1 - a) * v_raw
} encoder_config_t;

class Encoder {
public:
	Encoder();
	void init(encoder_config_t config);
	void start();
	void stop();
	void reset();
	void update(float dt);  // dt in seconds

	int32_t getCount();     // accumulated counts since reset (x4 decoding)
	float getAngle();       // rad, accumulated
	float getRevolutions();
	float getVelocity();    // rad/s

	encoder_config_t config;

private:
	uint32_t _last_cnt = 0;
	int32_t _count = 0;
	float _angle = 0.0f;
	float _velocity = 0.0f;
	bool _running = false;
};

#endif /* HAL_TIM_MODULE_ENABLED */
#endif /* HARDWARE_ENCODER_ENCODER_H_ */
