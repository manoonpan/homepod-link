# HomePod Link

> [ภาษาไทย](README.md) | **English** | [中文](README.zh.md)

[![Latest Release](https://img.shields.io/github/v/release/manoonpan/homepod-link?label=Download&color=blue)](https://github.com/manoonpan/homepod-link/releases/latest)
[![CI](https://github.com/manoonpan/homepod-link/actions/workflows/ci.yml/badge.svg)](https://github.com/manoonpan/homepod-link/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
![Platform: Windows 10/11](https://img.shields.io/badge/Platform-Windows%2010%20%2F%2011-0078D6)

Stream Windows PC system audio to **HomePod** and **AirPlay** speakers directly from a lightweight system tray flyout.

## Screenshots

| Liquid Glass — Main | Liquid Glass — Settings |
| :---: | :---: |
| ![Liquid Glass Main](docs/screenshots/liquid-glass-main.png) | ![Liquid Glass Settings](docs/screenshots/liquid-glass-settings.png) |

| Win11 Dark — Main | Win11 Dark — Settings |
| :---: | :---: |
| ![Win11 Dark Main](docs/screenshots/win11-dark-main.png) | ![Win11 Dark Settings](docs/screenshots/win11-dark-settings.png) |

---

## Features

- **Modern System Tray Flyout** — Left-click the AirPlay tray icon to open the control panel (classic right-click menu is also available as a fallback).
- **2 Switchable Themes** — **Liquid Glass** (frosted translucent rounded flyout with drag-to-adjust capsule speaker sliders) and **Win11 Dark**.
- **Low-Latency Mode** — Switch between `~150 ms`, `~400 ms`, and `2s (Default)` on the fly for smoother video playback.
- **Auto Mute PC Speakers** — Automatically mutes your PC speakers while streaming and restores them on disconnect.
- **3 Languages** — Built-in switcher for **English**, **ภาษาไทย**, and **中文**.
- **Adaptive Taskbar Icon** — Crisp AirPlay icon that automatically adapts to Windows Dark and Light taskbars, with a live status dot.
- **Auto-Reconnect & One-Click Updates** — Reconnects automatically if the stream drops, and notifies you when a new GitHub Release is available.
- **CLI Included** — Command-line tool (`homepod.exe`) for scanning, test tones, playing audio files, and live streaming.

---

## Installation

### Option 1: Windows Installer (Recommended)

Download **`HomePodLink-Setup-<version>.exe`** from [GitHub Releases](https://github.com/manoonpan/homepod-link/releases/latest) and run it. No Python required.

- Installs per-user (no admin rights required) to `%LOCALAPPDATA%\Programs\HomePod Link`.
- **Windows SmartScreen:** Because the installer is not code-signed yet, click **More info → Run anyway** if prompted.
- **Windows Firewall:** Click **Allow** (at least on Private networks) on first connection.
- **Upgrading:** Just run the newer installer directly over the existing version, or click the **`↑ vX.Y.Z`** update button inside the app.
- **Uninstall:** Windows Settings → Apps → **HomePod Link**. User settings live in `%USERPROFILE%\.homepod-link\`.

### Option 2: From Source (Developers)

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\homepod-tray.exe
```

---

## Usage

### System Tray App

- **Left-click** the AirPlay icon next to the clock to open/close the flyout panel:
  - Click a speaker (or `○` / `✓`) to connect or disconnect.
  - Drag across the active speaker capsule (or scroll the mouse wheel) to adjust volume.
  - Switch **Latency Mode** (`~150 ms` / `~400 ms` / `2s`) anytime.
  - Quick toggles: **Mute PC**, **Auto-Connect**, **Run at Login**.
  - Click **`⚙`** for **Theme**, **Language**, **Show all AirPlay devices**, **Test tone**, **Open log folder**, and **Check updates**.
- **Right-click** the tray icon for the classic context menu.

### Command Line (`homepod.exe`)

```powershell
homepod scan                 # Find HomePods on the local network
homepod tone                 # Play a 2-second test tone
homepod play song.mp3        # Play a WAV/MP3/FLAC/OGG file
homepod live                 # Stream PC system audio (Ctrl+C to stop)
```

Global options (placed **before** the subcommand, e.g. `homepod --timeout 5 scan`): `--name "Living Room"` (or IP), `--timeout 5`, `--all`.
Playback options (`tone` / `play` / `live`): `--volume 0-100`.

---

## Requirements & Notes

- **HomePod setup:** In the Apple Home app, set *"Allow Speaker & TV Access"* to **"Everyone"** or **"Anyone On the Same Network"**.
- **Mac (AirPlay Receiver):** Enable *System Settings → General → AirDrop & Handoff → AirPlay Receiver*, set *"Allow AirPlay for"* to **"Anyone on the same network"**, and disable password requirement.
- **Latency:** Default `2s` uses standard AirPlay buffering; `~150 ms` and `~400 ms` reduce latency for videos (stability depends on Wi-Fi quality).
- **Single-speaker & one-way audio:** Streams to one AirPlay receiver at a time; HomePod's built-in microphone cannot be used as a Windows microphone (Apple AirPlay protocol limitation).
- **6.7-hour stream cap:** The tray app automatically reconnects when a stream session reaches ~6.7 hours.

---

## Building the Installer & Running Tests

Requires the dev `.venv` and Inno Setup 6 (`winget install JRSoftware.InnoSetup`):

```powershell
.\.venv\Scripts\python.exe -m pytest             # Offline unit tests
.\.venv\Scripts\python.exe -m pytest --homepod   # Includes live HomePod tests
.\packaging\build.ps1                            # Builds packaging\dist\HomePodLink-Setup-<version>.exe
```

See [GitHub Releases](https://github.com/manoonpan/homepod-link/releases) for release history and changelogs.

---

Developed by **[autonuk](https://github.com/manoonpan)** · [MIT License](LICENSE)
