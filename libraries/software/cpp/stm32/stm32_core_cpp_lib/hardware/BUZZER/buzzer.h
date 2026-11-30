/*
 * buzzer.h
 *
 *  Passive buzzer on a PWM channel. Non-blocking beep patterns:
 *  call update() periodically (e.g. every 10 ms from a housekeeping task).
 */

#ifndef HARDWARE_BUZZER_BUZZER_H_
#define HARDWARE_BUZZER_BUZZER_H_

#include "../PWM/pwm.h"

#ifdef HAL_TIM_MODULE_ENABLED

typedef struct buzzer_config_t {
	TIM_HandleTypeDef *htim;
	uint32_t channel;
} buzzer_config_t;

typedef struct __attribute__((packed)) buzzer_beep_t {
	uint16_t frequency;   // Hz
	uint16_t on_time_ms;  // length of one tone, the pause between repeats is the same
	uint8_t repeats;      // number of tones
} buzzer_beep_t;

class core_hardware_Buzzer {
public:
	core_hardware_Buzzer();
	void init(buzzer_config_t config);
	void init(TIM_HandleTypeDef *htim, uint32_t channel);

	void beep(uint16_t frequency, uint16_t on_time_ms, uint8_t repeats = 1);
	void beep(buzzer_beep_t beep);
	void tone(uint16_t frequency);  // continuous tone until stop()
	void stop();
	bool isActive();
	void update();                  // advances the beep pattern, call every ~10 ms

private:
	core_hardware_PWM _pwm;
	buzzer_beep_t _pattern = { 0 };
	uint8_t _remaining = 0;
	bool _on = false;
	bool _active = false;
	uint32_t _phase_start = 0;
	void _toneOn(uint16_t frequency);
	void _toneOff();
};

#endif /* HAL_TIM_MODULE_ENABLED */
#endif /* HARDWARE_BUZZER_BUZZER_H_ */
