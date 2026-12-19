# MuLabs Ticker (firmware v0.1)

A MuLabs Kits product: a small desk screen that shows what MarketPlayground users are betting on right now.
Each trending theme rotates every 12 seconds: the theme, which way people lean, the idea behind it and the stocks it moves.
Data: the public, read-only `GET /v4/trending` endpoint of the MarketPlayground backend (no account or key needed).

**Hardware:** LilyGO T-Display-S3 (ESP32-S3, 1.9" 170x320 LCD, USB-C, two buttons). No soldering.

**Set up from a phone:** on first boot the Ticker opens a WiFi network called `MuLabs-Ticker`. Join it, pick your home WiFi,
and the Ticker starts showing ideas. Bottom button = next theme, top button = previous, hold top 5 s = forget WiFi.

**Build (Arduino IDE 2):** ESP32 boards package by Espressif; board "LilyGO T-Display-S3" (or ESP32S3 Dev Module with USB CDC on boot,
OPI PSRAM). Libraries: TFT_eSPI (in its `User_Setup_Select.h`, enable `Setup206_LilyGo_T_Display_S3.h`), ArduinoJson 7, WiFiManager (tzapu).

**Status:** written Dec 18, 2026. Not yet compiled or run on hardware (this build machine cannot reach the ESP32 toolchain); first compile and test happen on the first board.
Practice money only on MarketPlayground; the Ticker shows ideas, not investment advice.
