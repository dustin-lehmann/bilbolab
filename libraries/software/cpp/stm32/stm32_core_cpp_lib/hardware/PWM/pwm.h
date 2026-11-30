/*
 * pwm.h
 *
 *  One PWM output channel of a timer that CubeMX configured for "PWM Generation".
 *  Duty cycle, pulse width (servos) and frequency (buzzer) can be changed at runtime.
 *  Changing the frequency changes the timer period, i.e. all channels of that timer.
 */

#ifndef CORE_HARDWARE_PWM_PWM_H_
#define CORE_HARDWARE_PWM_PWM_H_

#include "../../core_includes.h"

#ifdef HAL_TIM_MODULE_ENABLED

/* Clock that feeds the timer's counter before the prescaler (handles the x2 rule of the APB buses) */
uint32_t core_hardware_timerClockFrequency(TIM_HandleTypeDef *htim);

typedef struct core_hardware_pwm_config_t {
	TIM_HandleTypeDef *htim;
	uint32_t channel;  // TIM_CHANNEL_1 ... TIM_CHANNEL_4
} core_hardware_pwm_config_t;

class core_hardware_PWM {
public:
	core_hardware_PWM();
	void init(core_hardware_pwm_config_t config);
	void init(TIM_HandleTypeDef *htim, uint32_t channel);
	void start();
	void stop();

	void setDutyCycle(float duty);      // 0.0 ... 1.0
	float getDutyCycle();
	void setPulseWidth(uint32_t us);    // high time in microseconds (servos: 1000 ... 2000)
	void setFrequency(float frequency); // Hz, changes the period of the whole timer
	float getFrequency();
	float getTickFrequency();           // counter clock after the prescaler [Hz]

	core_hardware_pwm_config_t config;

private:
	float _duty = 0.0f;
	bool _running = false;
};

#endif /* HAL_TIM_MODULE_ENABLED */
#endif /* CORE_HARDWARE_PWM_PWM_H_ */
