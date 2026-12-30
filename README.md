# ESP32 IRK Pair

Get the Bluetooth **Identity Resolving Key (IRK)** of a device you own through an ordinary pairing session. A spare ESP32 handles Bluetooth. A small desktop app displays one masked result and copies it only when you choose **Copy to clipboard**.

A common use is [Home Assistant’s Private BLE Device integration](https://www.home-assistant.io/integrations/private_ble_device/). Phones and watches can rotate their Bluetooth addresses. An IRK lets a trusted receiver recognize the same device as its address changes.

**No Mac, Wi-Fi credentials, MQTT broker or Home Assistant installation is needed for enrollment.** The app talks to the board over a serial cable. Once the software is installed, pairing works offline.

> [!IMPORTANT]
> Only enroll devices you own or have explicit permission to manage. An IRK can identify a device over time. Keep it as private as a password. Never post keys, serial logs or unmasked screenshots in issues.

## Choose a board

Use a spare board and a USB **data** cable. Flashing replaces existing firmware and can overwrite settings. Back up anything you need first.

| PlatformIO environment | Reference hardware | Port to use in the app |
| --- | --- | --- |
| `c6` | ESP32-C6, 4 MB, including Seeed Studio XIAO ESP32-C6 | Native USB Serial/JTAG |
| `c3` | ESP32-C3-DevKitM-1, 4 MB, with native USB wired | Native USB Serial/JTAG |
| `s3` | ESP32-S3-DevKitC-1 N8, 8 MB | Native USB Serial/JTAG |
| `esp32` | Classic ESP32 Dev Module, 4 MB | USB-to-UART bridge on UART0 |

The original XIAO ESP32-C6 prototype successfully paired a phone and a watch. The other targets are build profiles without physical pairing tests. Device firmware and OS versions affect whether they share an IRK.

On boards with two connectors, use the native **USB** connector for the C-series and S3 profiles. A board with only a USB-to-UART bridge needs a UART console configuration. See [board setup](BOARDS.md). ESP32-S2 has no Bluetooth radio.

## Install

Download the [source ZIP](https://github.com/d0ubl33/esp32-irk-pair/archive/refs/heads/main.zip) and extract it, or run the following commands.

```sh
git clone https://github.com/d0ubl33/esp32-irk-pair.git
cd esp32-irk-pair
```

Open a terminal in the project folder. Use Python 3.10 or 3.11 with Tk. Check Tk with `python -m tkinter`. On Debian and Ubuntu the packages are `python3-tk` and `python3-venv`.

### 1. Prepare Python

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If activation is blocked, use `.\.venv\Scripts\python.exe` in place of `python` below.

**macOS or Linux**

```sh
python3 -m venv .venv
source .venv/bin/activate
```

**All platforms**

```sh
python -m pip install -r requirements.txt
python -m pip install platformio
python -m platformio device list
```

PlatformIO is only needed to build or flash. If you already have the firmware installed, you can skip PlatformIO and jump to step 3.

### 2. Flash the ESP32

Close any serial monitors. Replace `c6` with the environment from the table and `COM7` with your board’s port. On Linux and macOS this might look like `/dev/ttyACM0` or `/dev/cu.usbmodem101`.

```sh
python -m platformio run -e c6 -t upload --upload-port COM7
```

The first build downloads the ESP-IDF toolchain and can take several minutes. Wait for a successful upload. If the board stays in download mode, press Reset once. The serial port may change.

### 3. Pair one device

```sh
python pair.py
```

1. Select the correct serial port and click **Connect**. The app checks for compatible firmware before enabling pairing.
2. Click **Start pairing**. You have two minutes. In the Bluetooth settings of the device you own, select the exact **IRK Pair XXXX** name shown in the app.
3. Accept the pairing prompt if one appears. On a watch, open Bluetooth settings on the watch itself and check the health devices section. The board advertises a heart-rate service for discovery and sends no measurements.
4. Once the key arrives, the board restarts and the app releases the serial port. Click **Copy to clipboard** to export the 32 hexadecimal characters, or **Show** to inspect them privately.
5. Paste the result directly into a trusted destination. Forget the temporary **IRK Pair** accessory on your device. Click **Clear** before reconnecting to pair another device.

**Clipboard privacy:** Copy replaces the current clipboard. Clipboard managers, history and sync can keep copies. Clear and closing the app remove the displayed result only. Clear your clipboard history separately if needed.

## Use with Home Assistant

1. Have a working Bluetooth adapter or [ESPHome Bluetooth proxy](https://esphome.io/components/bluetooth_proxy/) online. This enrollment firmware does not act as a proxy.
2. Keep the device nearby with Bluetooth enabled. In Home Assistant open **Settings → Devices & services → Add integration → Private BLE Device**.
3. Paste the IRK and complete setup. Home Assistant checks for a matching live advertisement. Verify the resulting tracker with the device nearby and then out of range.

A tracked device can stay home when its owner leaves. Combine it with other occupancy signals before acting on absence. Keep the IRK out of public configuration files.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| No port appears | Try a data cable, check the board driver and serial permissions, then click Refresh. |
| Port unavailable | Close serial monitors and any second pairing window. |
| No response after Connect | Check the USB connector and console type in [BOARDS.md](BOARDS.md). Reset the board, refresh the list and reconnect. |
| The accessory does not appear | Start pairing first. Look for the current name. Forget stale temporary pairings and retry. |
| The app times out or returns no key | Some devices do not distribute an IRK. Retry once nearby, accepting the pairing on the intended device. |
| Home Assistant rejects a key | Verify receiver coverage and current advertising. Pair only one device at a time and paste the entire result without spaces. |

## Privacy and limitations

The firmware uses ESP-IDF NimBLE bonding with persistent bond storage disabled. A random accessory name is generated at boot. Advertising starts only after a local request. The desktop app does not save keys to files, upload them or print them. The serial connection carries the result in plaintext. Use a trusted computer and do not run a serial logger.

Pair in a private location. The board has no display or keypad to authenticate which nearby device connects first. Cancel if the connection is unexpected. The app validates the result format. Home Assistant checks whether it matches a nearby device.

## Development

Run `python -m unittest discover -s tests -v` for the protocol and window tests. The tests use artificial serial messages and a mocked clipboard. The window test needs a working Tk display. See [BOARDS.md](BOARDS.md) for additional build profiles and references.

[MIT license](LICENSE) · Built with ESP-IDF, NimBLE, PlatformIO, Python, Tk and pySerial.
