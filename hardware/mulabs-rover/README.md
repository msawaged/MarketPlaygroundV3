# MuLabs Rover (firmware v0.1)

A MuLabs Kits product: a small camera robot you build yourself and drive from any phone or laptop browser on your home WiFi.
The ready-made sibling is MuLabs Roam (MuLabs Home line), sourced from a factory.

**Privacy first:** video and driving stay on your home network. Nothing goes to MuLabs or a cloud. A 6-digit drive key is
created on first boot (shown in the setup portal and on the USB serial monitor) so guests on your WiFi can't watch or drive.

## What it does
- Live camera at `http://rover.local` (640x480 MJPEG on port 81)
- On-screen joystick for phones, W A S D / arrow keys on a laptop
- Safety stop: motors stop if the page loses contact for 0.6 s, or when you let go
- Setup from a phone: first boot opens WiFi network `MuLabs-Rover`; pick your home WiFi, note the drive key
- Hold the BOOT button 5 s: forget WiFi and make a new drive key

## Parts (estimates, re-check before pricing the kit)
| Part | Est. cost |
|---|---|
| Seeed Studio XIAO ESP32S3 Sense (board + camera) | ~$14 |
| DRV8833 dual motor driver | ~$2-3 |
| 2x N20 gear motors (6 V, ~300 rpm) + wheels | ~$7-9 |
| Ball caster | ~$1 |
| 1S 3.7 V LiPo or 18650 + holder, slide switch | ~$5-7 |
| MuLabs printed body (needs the printer) | ~$1-2 filament |
| **Total parts** | **~$30-36** (planned kit price ~$69) |

## Wiring
| XIAO ESP32S3 | DRV8833 |
|---|---|
| D0 (GPIO1) | AIN1 |
| D1 (GPIO2) | AIN2 |
| D2 (GPIO3) | BIN1 |
| D3 (GPIO4) | BIN2 |
| 3V3 | nSLEEP / EEP |
| GND | GND |
| Battery + (through switch) | VM |

Left motor on AOUT1/AOUT2, right motor on BOUT1/BOUT2. Battery on the XIAO's BAT+/BAT- pads so it charges over USB-C.
If a motor spins backwards, swap its two wires.

## Build (Arduino IDE 2)
ESP32 boards package by Espressif, version 3.x. Board: "XIAO_ESP32S3", PSRAM: "OPI PSRAM". Library: WiFiManager (tzapu).

## Status
Written Dec 19, 2026. The drive page was tested in a browser against a stand-in robot (joystick, keys, stop on release all work).
The firmware has NOT been compiled or run on a board yet (this build machine can't reach the ESP32 toolchain).
First compile and drive test happen on the first board.

## Next (v0.2)
- Drive from outside the home, still private (e.g. a Tailscale guide)
- Battery level on the drive page, headlight LED
- Printed body design (after the printer arrives)
