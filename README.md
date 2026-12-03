# Litio Optionless

Modern PyQt6 desktop configurator and low-latency background daemon for multi-button wireless mice on Linux (built on top of `logiops` / `logid`, HID++ 2.0, `evdev`, AT-SPI2, and `pynput`).

## Features
- **Interactive Vector Device View & Pairing:** Clickable button callouts with automatic device detection, live battery/connection status, and built-in Logi Bolt & Bluetooth pairing.
- **Per-App Radial Orbit Rings & Center Hold Modifier:** 8-bubble radial menu with automatic `WM_CLASS` profile switching, built-in templates (e.g., Inkscape tools), and a scroll-through center hold modifier (such as holding `Ctrl` to zoom while keeping the ring open).
- **Dedicated Haptics Engine (HID++ `0x19B0` & `0x19C0`):**
  - Configurable haptic strength, waveform patterns (`0–14`), and thumb haptic panel pressure threshold.
  - **UI Hover Micro-Ticks (AT-SPI2):** Subtle per-profile tactile feedback when hovering over buttons, browser tabs, menus, or web links with dedicated hover intensity.
  - **Mail & Messenger Vibration Alerts:** Custom per-app haptic waveforms (Thunderbird, Telegram, Signal, Discord, Slack, and general notifications) with dedicated alert intensity and priority lock so active alerts are never interrupted by hover ticks.
- **Smooth Proportional 4-Way Gestures:** Hold the thumb gesture button and move the mouse to smoothly adjust display brightness, fine volume (with native desktop OSD), or custom shortcuts.
- **Application-Specific Profiles:** Automatic `WM_CLASS` window detection, one-click window class picker, profile duplication, and `.json` import/export (`YYYYMMDD_litio_<profile>.json`).
- **Pointer & Scroll Tuning:** Live DPI slider (`400`–`4000 DPI`), SmartShift free-spin threshold and ratchet torque control, natural scroll inversion, and native horizontal thumbwheel pass-through (`divert: false`).
- **Multilingual Interface (5 Languages):** Full UI and Orbit Ring support in **Deutsch (`de`)**, **English (`en`)**, **Español (`es`)**, **Français (`fr`)**, and **Esperanto (`eo`)** with automatic system locale detection.

## Quick Install (Debian / Ubuntu / Linux Mint)
```bash
git clone https://github.com/s0me1sp3c14l/litio-optionless.git
cd litio-optionless
./install.sh
```

## Disclaimer
Litio Optionless is an independent open-source project and is not affiliated with, endorsed by, or sponsored by Logitech International S.A. All product names and trademarks belong to their respective owners.

## Eigene Spezial-Bubbles entwickeln
Eine Vorlage und Architektur-Übersicht für eigene Spezial-Bubbles (Klick + Scrollrad + Daumenrad + Gauge) findest du in [SPEZIAL_BUBBLES_GUIDE.md](SPEZIAL_BUBBLES_GUIDE.md).
