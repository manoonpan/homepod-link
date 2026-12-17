# HomePod Link

> [ภาษาไทย](README.md) | [English](README.en.md) | **中文**

[![Latest Release](https://img.shields.io/github/v/release/manoonpan/homepod-link?label=Download&color=blue)](https://github.com/manoonpan/homepod-link/releases/latest)
[![CI](https://github.com/manoonpan/homepod-link/actions/workflows/ci.yml/badge.svg)](https://github.com/manoonpan/homepod-link/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
![Platform: Windows 10/11](https://img.shields.io/badge/Platform-Windows%2010%20%2F%2011-0078D6)

将 Windows 电脑的系统音频通过 **AirPlay** 发送到 **HomePod** 或其他 AirPlay 扬声器，支持轻量化系统托盘控制面板。

## 界面预览 (Screenshots)

| Liquid Glass — 主界面 | Liquid Glass — 更多设置 |
| :---: | :---: |
| ![Liquid Glass Main](docs/screenshots/liquid-glass-main.png) | ![Liquid Glass Settings](docs/screenshots/liquid-glass-settings.png) |

| Win11 Dark — 主界面 | Win11 Dark — 更多设置 |
| :---: | :---: |
| ![Win11 Dark Main](docs/screenshots/win11-dark-main.png) | ![Win11 Dark Settings](docs/screenshots/win11-dark-settings.png) |

---

## 主要功能

- **系统托盘弹出控制面板** — 左键点击托盘 AirPlay 图标打开控制面板（同时保留传统右键菜单）。
- **双主题切换** — 支持 **Liquid Glass**（圆角半透明毛玻璃风格，可直接在扬声器胶囊条上拖动调节音量）和 **Win11 Dark**。
- **低延迟模式（Latency Mode）** — 支持实时切换 `~150 ms`、`~400 ms` 和 `2s (默认)`，观看视频更同步。
- **自动静音电脑扬声器** — 连接期间自动静音电脑本地扬声器，断开后自动恢复。
- **多语言界面** — 内置 **中文**、**English** 和 **ภาษาไทย** 即时切换。
- **自适应任务栏图标** — 自动适配 Windows 深色/浅色任务栏，并带有实时连接状态指示点。
- **自动重连与一键更新** — 断线自动重连，并自动检查 GitHub Releases 新版本，支持一键下载更新。
- **命令行工具（CLI）** — 内置 `homepod.exe`，支持扫描设备、播放测试音、播放音频文件和实时推流。

---

## 安装

### 方式 1：Windows 安装包（推荐）

从 [GitHub Releases](https://github.com/manoonpan/homepod-link/releases/latest) 下载 **`HomePodLink-Setup-<version>.exe`** 并双击安装，无需安装 Python。

- 单用户安装（无需管理员权限），默认安装至 `%LOCALAPPDATA%\Programs\HomePod Link`。
- **Windows SmartScreen 提示：** 由于安装包暂未进行代码签名，如出现提示请点击 **更多信息 → 仍要运行**。
- **Windows 防火墙：** 首次连接时请点击 **允许访问**（至少允许专用网络）。
- **版本更新：** 直接点击应用内的 **`↑ vX.Y.Z`** 更新按钮，或运行新版安装包覆盖安装即可。
- **卸载：** Windows 设置 → 应用 → **HomePod Link**（配置文件与日志保存在 `%USERPROFILE%\.homepod-link\`）。

### 方式 2：从源码运行（开发者）

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\homepod-tray.exe
```

---

## 使用说明

### 系统托盘应用

- **左键点击**任务栏右下角的 AirPlay 图标打开/关闭控制面板：
  - 点击设备（或右侧 `○` / `✓`）连接或断开，列表同时显示设备 IP 与型号。
  - 在正在播放的设备胶囊条上左右拖动（或滚动鼠标滚轮）即可调节音量。
  - 可随时切换**延迟模式**（`~150 ms` / `~400 ms` / `2s`）。
  - 快捷开关：**静音电脑**、**自动连接**、**开机自启**。
  - 点击 **`⚙`** 进入更多设置：**主题**、**语言**、**显示所有 AirPlay 设备**、**测试音 (Tone)**、**打开日志文件夹**、**检查更新**。
- **右键点击**图标可打开传统菜单。

### 命令行（`homepod.exe`）

```powershell
homepod scan                 # 搜索局域网内的 HomePod
homepod tone                 # 播放 2 秒测试音
homepod play song.mp3        # 播放 WAV/MP3/FLAC/OGG 文件
homepod live                 # 实时推送电脑系统音频（按 Ctrl+C 停止）
```

通用选项（需放在子命令**之前**，例如 `homepod --timeout 5 scan`）：`--name "Living Room"`（或 IP）、`--timeout 5`、`--all`。
播放选项（`tone` / `play` / `live`）：`--volume 0-100`。

---

## 使用要求与限制

- **HomePod 设置：** 在 Apple“家庭”App 中将“允许扬声器与电视访问”设为 **“同一网络中的任何人”**。
- **连接至 Mac：** 在 *系统设置 → 通用 → 隔空投送与接力 → 隔空播放接收器* 中开启接收器，设为 **“同一网络中的任何人”** 并关闭密码。
- **音频延迟：** 默认 `2s` 为标准 AirPlay 缓冲；`~150 ms` 和 `~400 ms` 可明显降低观看视频时的延迟（稳定性取决于 Wi-Fi 信号）。
- **单设备单向音频：** 每次仅支持推送到 1 台 AirPlay 设备（暂不支持多房间 / 立体声配对）；受 Apple AirPlay 协议限制，无法将 HomePod 麦克风用作 Windows 麦克风。
- **单次推流时长上限约 6.7 小时：** 托盘应用会在到达上限后自动重连。

---

## 构建安装包与运行测试

需要配置 `.venv` 并安装 Inno Setup 6（`winget install JRSoftware.InnoSetup`）：

```powershell
.\.venv\Scripts\python.exe -m pytest             # 离线单元测试
.\.venv\Scripts\python.exe -m pytest --homepod   # 包含真实 HomePod 测试
.\packaging\build.ps1                            # 构建 packaging\dist\HomePodLink-Setup-<version>.exe
```

版本历史与更新日志请查看 [GitHub Releases](https://github.com/manoonpan/homepod-link/releases)。

---

开发者：**[autonuk](https://github.com/manoonpan)** · [MIT License](LICENSE)
