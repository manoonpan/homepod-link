# HomePod Link

> **ภาษาไทย** | [English](README.en.md) | [中文](README.zh.md)

[![Latest Release](https://img.shields.io/github/v/release/manoonpan/homepod-link?label=Download&color=blue)](https://github.com/manoonpan/homepod-link/releases/latest)
[![CI](https://github.com/manoonpan/homepod-link/actions/workflows/ci.yml/badge.svg)](https://github.com/manoonpan/homepod-link/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
![Platform: Windows 10/11](https://img.shields.io/badge/Platform-Windows%2010%20%2F%2011-0078D6)

ส่งเสียงจากคอมพิวเตอร์ Windows ไปออกลำโพง **HomePod** และอุปกรณ์ **AirPlay** ผ่านแผงควบคุมข้างนาฬิกา

## ภาพหน้าจอ (Screenshots)

| Liquid Glass — หน้าหลัก | Liquid Glass — การตั้งค่า |
| :---: | :---: |
| ![Liquid Glass Main](docs/screenshots/liquid-glass-main.png) | ![Liquid Glass Settings](docs/screenshots/liquid-glass-settings.png) |

| Win11 Dark — หน้าหลัก | Win11 Dark — การตั้งค่า |
| :---: | :---: |
| ![Win11 Dark Main](docs/screenshots/win11-dark-main.png) | ![Win11 Dark Settings](docs/screenshots/win11-dark-settings.png) |

---

## ความสามารถหลัก

- **แผงควบคุมแบบ Flyout ข้างนาฬิกา** — คลิกซ้ายที่ไอคอน AirPlay เพื่อเปิด/ปิดแผงควบคุม (เมนูคลิกขวาแบบดั้งเดิมยังใช้งานได้ครบ)
- **สลับได้ 2 ธีม** — **Liquid Glass** (กระจกฝ้าขอบโค้งโปร่งแสง ลากปรับเสียงบนแถบชื่อลำโพงได้เลย) และ **Win11 Dark**
- **โหมดลดความหน่วง (Latency Mode)** — สลับระหว่าง `~150 ms`, `~400 ms`, และ `2s (ปกติ)` ได้ทันทีเพื่อดูวิดีโอลื่นขึ้น
- **ปิดเสียงลำโพงคอมอัตโนมัติ** — ปิดเสียงลำโพง PC ระหว่างส่งเสียงไป HomePod และคืนเสียงให้เองเมื่อตัดการเชื่อมต่อ
- **รองรับ 3 ภาษา** — สลับได้ทันทีระหว่าง **ไทย**, **English**, และ **中文**
- **ไอคอนปรับสีตาม Taskbar อัตโนมัติ** — ไอคอน AirPlay เปลี่ยนสีขาว/เข้มตาม Windows Dark และ Light Mode พร้อมจุดสีบอกสถานะ
- **ต่อใหม่อัตโนมัติ & แจ้งเตือนอัปเดต** — ต่อใหม่เองทุก 3 วินาทีเมื่อสัญญาณหลุด และมีปุ่มแจ้งเตือนอัปเดตในคลิกเดียวจาก GitHub Releases
- **มีเครื่องมือบรรทัดคำสั่ง (CLI)** — `homepod.exe` สำหรับสแกน, ทดสอบเสียง, เล่นไฟล์เพลง, และสตรีมเสียงสด

---

## การติดตั้ง

### แบบที่ 1: ตัวติดตั้ง setup.exe (แนะนำ)

ดาวน์โหลดไฟล์ **`HomePodLink-Setup-<version>.exe`** จากหน้า [GitHub Releases](https://github.com/manoonpan/homepod-link/releases/latest) แล้วดับเบิลคลิกติดตั้ง เครื่องไม่ต้องมี Python

- ติดตั้งให้ผู้ใช้คนเดียว ไม่ต้องใช้สิทธิ์ Admin ลงที่ `%LOCALAPPDATA%\Programs\HomePod Link`
- **Windows SmartScreen:** ตัวติดตั้งยังไม่ได้ลงลายเซ็นดิจิทัล หากขึ้นแจ้งเตือนให้กด **More info → Run anyway**
- **Windows Firewall:** ครั้งแรกที่เชื่อมต่อหากถามสิทธิ์ ให้กด **อนุญาต (Allow)** อย่างน้อยเครือข่ายส่วนตัว
- **อัปเดตเวอร์ชัน:** กดปุ่ม **`↑ vX.Y.Z`** ในแอปเพื่ออัปเดตอัตโนมัติ หรือรัน `setup.exe` ตัวใหม่ทับได้เลย
- **ถอนการติดตั้ง:** Settings → Apps → **HomePod Link** (ไฟล์ตั้งค่าและ log อยู่ที่ `%USERPROFILE%\.homepod-link\`)

### แบบที่ 2: จากซอร์สโค้ด (สำหรับนักพัฒนา)

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\homepod-tray.exe
```

---

## การใช้งาน

### แอป Tray

- **คลิกซ้ายที่ไอคอน AirPlay ข้างนาฬิกา** เพื่อเปิด/ปิดแผงควบคุม:
  - กดชื่อลำโพง (หรือวงกลม `○` / `✓`) เพื่อเชื่อมต่อหรือตัดการเชื่อมต่อ พร้อมแสดง IP และรุ่นลำโพง
  - ลากซ้าย-ขวาบนแถบชื่อลำโพงที่กำลังเล่น (หรือหมุนลูกกลิ้งเมาส์) เพื่อปรับระดับเสียง
  - สลับ **ความหน่วง (`~150 ms` / `~400 ms` / `2s (ปกติ)`)** ขณะสตรีมได้ทันที
  - ปุ่มลัดพร้อมไอคอน: **ปิดเสียงคอม**, **เชื่อมอัตโนมัติ**, **เปิดพร้อมเครื่อง**
  - กด **`⚙`** เพื่อสลับ **ธีม**, **ภาษา**, **แสดงอุปกรณ์ AirPlay ทั้งหมด**, **ทดสอบเสียง (Tone)**, **เปิดโฟลเดอร์ Log**, และ **เช็กอัปเดต**
- **คลิกขวา** เพื่อเปิดเมนูแบบดั้งเดิม

### บรรทัดคำสั่ง (`homepod.exe`)

```powershell
homepod scan                 # ค้นหา HomePod ในวงแลน
homepod tone                 # เล่นเสียงทดสอบ 2 วินาที
homepod play song.mp3        # เล่นไฟล์ WAV/MP3/FLAC/OGG
homepod live                 # ส่งเสียงทั้งเครื่อง (กด Ctrl+C เพื่อหยุด)
```

ตัวเลือกร่วม (ใส่**ก่อน**ชื่อคำสั่ง เช่น `homepod --timeout 5 scan`): `--name "Living Room"` (หรือใส่ IP), `--timeout 5`, `--all`
ตัวเลือกเสียง (`tone` / `play` / `live`): `--volume 0-100`

---

## ข้อกำหนดและข้อจำกัด

- **ตั้งค่า HomePod:** ในแอป Home ให้ตั้ง *"อนุญาตการเข้าถึงลำโพง"* เป็น **"ทุกคนในเครือข่ายเดียวกัน"**
- **เชื่อมต่อไป Mac:** เปิด *System Settings → General → AirDrop & Handoff → AirPlay Receiver* และตั้งเป็น **"Anyone on the same network"** โดยปิดรหัสผ่าน
- **ความหน่วงเสียง:** ค่าเริ่มต้น `2s (ปกติ)` เป็นความหน่วงมาตรฐานของ AirPlay; โหมด `~150 ms` และ `~400 ms` ช่วยลดดีเลย์เวลาดูวิดีโอ (ความนิ่งขึ้นอยู่กับสัญญาณ Wi-Fi)
- **ส่งเสียงทางเดียวทีละ 1 อุปกรณ์:** ยังไม่รองรับ Multi-Room / Stereo Pair และไม่สามารถใช้ไมโครโฟนของ HomePod เป็นไมค์ให้ Windows ได้ (ข้อจำกัดของโปรโตคอล Apple AirPlay)
- **รอบสตรีมสูงสุด ~6.7 ชั่วโมง:** แอป tray จะต่อใหม่ให้อัตโนมัติเมื่อครบรอบ

---

## การสร้างตัวติดตั้งและการทดสอบ

ต้องมี `.venv` และ Inno Setup 6 (`winget install JRSoftware.InnoSetup`):

```powershell
.\.venv\Scripts\python.exe -m pytest             # เทสต์ออฟไลน์ ไม่ต้องมี HomePod
.\.venv\Scripts\python.exe -m pytest --homepod   # รวมเทสต์กับ HomePod จริง
.\packaging\build.ps1                            # สร้าง packaging\dist\HomePodLink-Setup-<version>.exe
```

ดูประวัติเวอร์ชันและการเปลี่ยนแปลงได้ที่ [GitHub Releases](https://github.com/manoonpan/homepod-link/releases)

---

พัฒนาโดย **[autonuk](https://github.com/manoonpan)** · [MIT License](LICENSE)
