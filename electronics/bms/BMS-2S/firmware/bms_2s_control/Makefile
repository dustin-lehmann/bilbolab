# Standalone build for the BMS-2S firmware (vision_zumo_power_v3, STM32L072KZ).
# Uses the GNU toolchain bundled with STM32CubeIDE if arm-none-eabi-gcc is not on PATH.
# Targets: make (elf/bin/hex in build/), make flash (ST-Link via STM32CubeProgrammer), make clean

TARGET   := bms_2s_control
BUILD    := build

CUBEIDE_GCC := $(firstword $(wildcard /Applications/STM32CubeIDE.app/Contents/Eclipse/plugins/com.st.stm32cube.ide.mcu.externaltools.gnu-tools-for-stm32.*/tools/bin/arm-none-eabi-gcc))
ifeq ($(shell command -v arm-none-eabi-gcc 2>/dev/null),)
  TOOLDIR := $(dir $(CUBEIDE_GCC))
else
  TOOLDIR :=
endif
CC      := $(TOOLDIR)arm-none-eabi-gcc
OBJCOPY := $(TOOLDIR)arm-none-eabi-objcopy
SIZE    := $(TOOLDIR)arm-none-eabi-size

PROGRAMMER := $(firstword $(wildcard /Applications/STMicroelectronics/STM32Cube/STM32CubeProgrammer/STM32CubeProgrammer.app/Contents/MacOs/bin/STM32_Programmer_CLI) STM32_Programmer_CLI)

C_SRCS := $(wildcard Core/Src/*.c) $(wildcard Drivers/STM32L0xx_HAL_Driver/Src/*.c)
S_SRCS := $(wildcard Core/Startup/*.s)
OBJS   := $(addprefix $(BUILD)/,$(C_SRCS:.c=.o) $(S_SRCS:.s=.o))

INCS   := -ICore/Inc -IDrivers/STM32L0xx_HAL_Driver/Inc -IDrivers/STM32L0xx_HAL_Driver/Inc/Legacy \
          -IDrivers/CMSIS/Device/ST/STM32L0xx/Include -IDrivers/CMSIS/Include
DEFS   := -DUSE_HAL_DRIVER -DSTM32L072xx
MCU    := -mcpu=cortex-m0plus -mthumb -mfloat-abi=soft
CFLAGS := $(MCU) -std=gnu11 -Os -g3 $(DEFS) $(INCS) -ffunction-sections -fdata-sections -Wall --specs=nano.specs -MMD -MP
LDFLAGS:= $(MCU) -T"STM32L072KZTX_FLASH.ld" --specs=nosys.specs --specs=nano.specs -Wl,-Map=$(BUILD)/$(TARGET).map -Wl,--gc-sections -static -Wl,--start-group -lc -lm -Wl,--end-group

all: $(BUILD)/$(TARGET).elf $(BUILD)/$(TARGET).bin $(BUILD)/$(TARGET).hex
	$(SIZE) $(BUILD)/$(TARGET).elf
	@mkdir -p bin && cp $(BUILD)/$(TARGET).elf $(BUILD)/$(TARGET).bin $(BUILD)/$(TARGET).hex bin/

$(BUILD)/%.o: %.c
	@mkdir -p $(dir $@)
	$(CC) $(CFLAGS) -c $< -o $@

$(BUILD)/%.o: %.s
	@mkdir -p $(dir $@)
	$(CC) $(MCU) -x assembler-with-cpp -c $< -o $@

$(BUILD)/$(TARGET).elf: $(OBJS)
	$(CC) $(OBJS) $(LDFLAGS) -o $@

$(BUILD)/%.bin: $(BUILD)/%.elf
	$(OBJCOPY) -O binary $< $@

$(BUILD)/%.hex: $(BUILD)/%.elf
	$(OBJCOPY) -O ihex $< $@

# Flash the prebuilt file in bin/ (no toolchain needed). Needs an ST-Link on the TC2030 header J6.
flash:
	"$(PROGRAMMER)" -c port=SWD mode=UR -w bin/$(TARGET).hex -v -rst

clean:
	rm -rf $(BUILD)

-include $(OBJS:.o=.d)
.PHONY: all flash clean
