# BMS-2S firmware (`bms_2s_control`)

Firmware for the 2S power / BMS board `vision_zumo_power_v3` (KiCad project in
`work/projects/electronics/projects/bms/BMS_2S`, used on the Frodo robot).

- MCU: STM32L072KZT6 (LQFP32)
- Charger: MP2615 (EN is **active low**, pulled up by R14 → charger off until the MCU pulls PA3 low)
- Pack sensing: INA219 on the internal I2C bus (address 0x40), IN- on `SHUNT_N` (pack side of switch Q1)
- Origin: recovered from `~/Seafile/work-archives/software/_archive/firmwares/bms-2s_firmware` (June 2022)

## Pin map

| Pin  | Function     | Net         |
|------|--------------|-------------|
| PA0  | ADC_IN0      | VBAT_PWR / 11 (after switch Q1) |
| PA1  | ADC_IN1      | V_CHG / 11 |
| PA3  | GPIO out     | CHG_EN (MP2615 EN, active low) |
| PC14 | GPIO out     | ENABLE_OUT (Q6 → Q5 output switch) |
| PA11 | GPIO out     | LED2 (low battery warning) |
| PA12 | GPIO out     | LED1 (unused) |
| PA9 / PA10 | I2C1  | SCL_INT / SDA_INT (INA219, PCT2075) |
| PA8 / PB4  | (I2C3, not used) | SCL_EXT / SDA_EXT to host connector J9 |
| PA13 / PA14 | SWD | J6 (TC2030-IDC-NL) |

## Behaviour

Every 250 ms:

1. Read `V_CHG` and `VBAT_PWR` via ADC (DMA, 2 channels).
2. Read the pack voltage from the INA219 bus-voltage register (`vpack`).
3. Charger enable (hysteresis): enable when `V_CHG > 11.0 V` **and** `vpack > 5.4 V`;
   disable when `V_CHG < 10.7 V` **or** `vpack < 5.4 V`.
4. Output enable (hysteresis): on when `VBAT_PWR > 6.8 V` **or** `V_CHG > 9.0 V`;
   off when `VBAT_PWR < 6.4 V` **and** `V_CHG < 8.6 V`.
5. LED2 on when `vpack < 6.8 V`.

If the INA219 read fails the charge gate falls back to `VBAT_PWR`, i.e. the original behaviour.

## Change history

**2026-09-08 – charge with the main switch off.**
The original firmware gated the charger on `VBAT_PWR`, which is *downstream* of the
main switch Q1 (J4). With the switch open that net reads ~0 V, the firmware assumed
"no battery" and never enabled the MP2615, so a plugged-in charger showed ACOK but
not CHGOK until the switch was closed. The gate now uses the INA219 pack voltage,
which is measured upstream of Q1. See `Core/Src/main.c`, USER CODE sections.

## Build

Either open the folder in STM32CubeIDE (File → Import → Existing Projects) and build,
or use the standalone Makefile, which picks up the GNU toolchain bundled with
STM32CubeIDE automatically:

```bash
cd projects/bilbolab/electronics/bms/BMS-2S/firmware/bms_2s_control
make            # builds build/ and copies .elf/.bin/.hex to bin/
make clean
```

Prebuilt outputs of the current source are in `bin/`.

## Flash

Connect an ST-Link (V2 or V3) to J6 (Tag-Connect TC2030-IDC-NL, 6 pins, no legs).
The board must be powered (plug in the charger or close the switch J4) because the
ST-Link only senses the target voltage, it does not supply it.

```bash
make flash
```

This runs STM32CubeProgrammer CLI:

```bash
STM32_Programmer_CLI -c port=SWD mode=UR -w bin/bms_2s_control.hex -v -rst
```

`mode=UR` (under reset) is needed because the firmware does not keep SWD clocked
otherwise. Alternatively use the STM32CubeProgrammer GUI or STM32CubeIDE → Run.

After flashing: plug in the 15 V charger with J4 open. ACOK **and** CHGOK should
light within about half a second.
