# Board setup

The board needs a BLE-capable Espressif chip and a serial connection to the computer. Choose the chip and USB wiring separately. The printed board name alone may not identify which connector carries the firmware console.

## Build profiles

| Environment | PlatformIO board definition | Firmware console | Flash |
| --- | --- | --- | --- |
| `esp32` | `esp32dev` | UART0, 115200 baud | 4 MB |
| `c3` | `esp32-c3-devkitm-1` | USB Serial/JTAG | 4 MB |
| `c6` | `esp32-c6-devkitm-1` | USB Serial/JTAG | 4 MB |
| `s3` | `esp32-s3-devkitc-1` | USB Serial/JTAG | 8 MB |

These are reference build definitions. For example, the C6 profile uses the DevKitM definition for the XIAO ESP32-C6. The firmware does not use board-specific LEDs, buttons or sensor pins. Check your module's flash capacity before uploading.

### Native USB or bridge?

- **Native USB Serial/JTAG** connects the computer directly to the ESP32 chip. The port can disappear briefly on reboot. Press Refresh if it changes.
- **USB-to-UART** uses a separate bridge such as CP210x or CH340. A successful flash through this bridge does not prove that the running firmware uses UART. If your board has two ports, try the native USB port after flashing a C3, C6 or S3.
- **Bridge-only C3, C6 or S3** boards need a UART build. In a fresh source copy, edit the matching target file, for example `sdkconfig.defaults.esp32c3`. Keep the flash capacity setting and replace the two console lines with the following.

```ini
CONFIG_ESP_CONSOLE_USB_SERIAL_JTAG=n
CONFIG_ESP_CONSOLE_UART_DEFAULT=y
CONFIG_ESP_CONSOLE_UART_BAUDRATE=115200
```

Use a fresh build environment when changing defaults. ESP-IDF preserves previously selected settings in generated files such as `sdkconfig.c3`. You can also use `python -m platformio run -e c3 -t menuconfig` to change the console for an existing build. Choose the default UART in the ESP System Settings console menu, save and rebuild. Verify UART0 is wired to the bridge. Do not leave a serial monitor open during enrollment.

## Building locally

Run from the root of the repository with PlatformIO Core installed. The default profile is C6. Build one target first.

```sh
python -m platformio run -e c6
python -m platformio device list
python -m platformio run -e c6 -t upload --upload-port COM7
```

Replace the example port with your own. The upload command writes the bootloader, partition table and application at the offsets appropriate for the selected target. Do not flash a standalone application image at address zero.

To check all supplied profiles without writing to a board, run the following.

```sh
python -m platformio run -e esp32 -e c3 -e c6 -e s3
```

## Adding a variant

1. Check the [PlatformIO board list](https://docs.platformio.org/en/latest/platforms/espressif32.html) for a definition supporting ESP-IDF and your chip. ESP8266 and ESP32-S2 lack BLE.
2. Add a uniquely named environment in `platformio.ini` with its `board` setting. The ESP-IDF framework and flash settings are inherited from `[env]`.
3. Check that the chip defaults match the board's flash and console. Keep NimBLE enabled with bond persistence disabled. Rebuild in a clean environment.
4. Verify Connect reports a matching accessory name, Cancel stops enrollment, and the board returns to idle after timeout. Test with your own device. Check that the resulting key works in [Private BLE Device](https://www.home-assistant.io/integrations/private_ble_device/).
5. For compatibility reports include board model, chip, flash size, connector, host OS and the stage that failed. Exclude IRKs, serial logs, Bluetooth addresses and device identifiers.

## Implementation notes

The app opens only the port you select. It checks firmware readiness before allowing a two-minute pairing window. The board advertises the standard heart-rate service for discoverability. NimBLE delivers the peer identity during bonding. The firmware formats the IRK for Home Assistant, sends it over serial and restarts. The app accepts one result after the expected advertising and connection messages, closes the port and masks the value.

The Python app also recognizes the original XIAO USB prototype. The board is idle after startup. It does not scan for nearby devices or run a background location service.

See [ESP-IDF NimBLE](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/bluetooth/nimble/index.html) and [PlatformIO upload options](https://docs.platformio.org/en/latest/core/userguide/cmd_run.html).
