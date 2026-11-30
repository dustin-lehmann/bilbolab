/*
 * core.h
 *
 *  Created on: Jul 6, 2022
 *      Author: Dustin Lehmann
 *
 *  Umbrella header of the core library. Optional modules are switched with the
 *  CORE_CONFIG_USE_* flags (core_default_config.h, or core_config.h with CORE_CONFIG_OVERWRITE).
 */

#ifndef CORE_CORE_H_
#define CORE_CORE_H_

#include "core_includes.h"
#include "utils/core_utils.h"
#include "utils/core_utils_delay.h"
#include "utils/core_debug.hpp"

#include <communication/uart_interface/core_comm_MessageQueue.h>
#include <communication/uart_interface/core_comm_UartInterface.h>

#include "hardware/LED/core_hardware_led.h"
#include "hardware/UART/core_hardware_UART.h"
#include "hardware/BUTTON/core_hardware_button.h"
#include "hardware/PWM/pwm.h"
#include "hardware/BUZZER/buzzer.h"
#include "hardware/ENCODER/encoder.h"
#include "hardware/ADC/core_hardware_adc.h"
#include "hardware/DAC/core_hardware_dac.h"
#include "hardware/I2C/core_hardware_i2c.h"

#include "control/pid/pid.h"

#if CORE_CONFIG_USE_SPI
#include "hardware/SPI/core_hardware_spi.h"
#endif

#if CORE_CONFIG_USE_BMI160
#include "sensors/IMU/bmi160.h"
#include "sensors/IMU/core_imu_helpers.h"
#endif

#if CORE_CONFIG_USE_I2C && CORE_CONFIG_USE_EEPROM
#include "memory/eeprom/core_memory_eeprom.h"
#endif

#if CORE_CONFIG_USE_LED_DRIVER
#include "hardware/board_hardware/core_board_LedDriver.h"
#endif

#if CORE_CONFIG_USE_MODBUS
#include "communication/modbus_rtu/modbus_rtu.h"
#endif

#if CORE_CONFIG_USE_CAN
#include "communication/can/can.h"
#endif

#if CORE_CONFIG_USE_MADGWICK
#include "ext/madgwick_ahrs/MadgwickAHRS.h"
#endif

#if defined(CORE_CONFIG_MCU_STM32H7)
#define _RAM_D2 __attribute__(( section(".ramd2block") ))
#else
#define _RAM_D2
#endif

#endif /* CORE_CORE_H_ */
