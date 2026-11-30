/*
 * hcsr04.h
 *
 *  HC-SR04 ultrasonic sensor on one timer: the trigger channel runs as PWM with a 10 us pulse
 *  (period = timer period, e.g. 60 ms, so the sensor is triggered continuously), the echo channel
 *  is reconfigured to input capture and measures the echo pulse width in the capture interrupt.
 *  The timer must tick at 1 MHz (prescaler set in CubeMX). The library defines
 *  HAL_TIM_IC_CaptureCallback(); do not define it elsewhere.
 */

#ifndef SENSORS_HCSR04_HCSR04_H_
#define SENSORS_HCSR04_HCSR04_H_

#include "../../core_includes.h"

#ifdef HAL_TIM_MODULE_ENABLED

#define HCSR04_MAX_INSTANCES 4

typedef struct hcsr04_config_t {
	TIM_HandleTypeDef *htim;
	uint32_t trigger_channel;  // TIM_CHANNEL_x configured as PWM output
	uint32_t echo_channel;     // TIM_CHANNEL_x (PWM in CubeMX is fine, it is reconfigured here)
} hcsr04_config_t;

class HCSR04 {
public:
	HCSR04();
	bool init(hcsr04_config_t config);
	void start();
	void stop();

	float distance = 0.0f;      // m, last valid measurement
	bool valid = false;         // false until the first echo and when the last echo was out of range
	uint32_t last_update = 0;   // millis() of the last valid echo
	uint32_t echo_us = 0;       // last echo pulse width

	void captureCallback(uint32_t captured);  // internal
	hcsr04_config_t config;
	uint32_t echo_active_channel = 0;         // internal: HAL_TIM_ACTIVE_CHANNEL_x of the echo channel

private:
	bool _waiting_rising = true;
	uint32_t _rise = 0;
};

#endif /* HAL_TIM_MODULE_ENABLED */
#endif /* SENSORS_HCSR04_HCSR04_H_ */
