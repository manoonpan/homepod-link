# homepod-link

ส่งเสียงจาก Windows ไป HomePod ผ่าน AirPlay (ต้นแบบ Python บน `pyatv`)

## ติดตั้ง

### แบบที่ 1: ตัวติดตั้ง setup.exe (สำหรับผู้ใช้ทั่วไป)

ดับเบิลคลิก `HomePodLink-Setup-<version>.exe` แล้วกดตามขั้นตอน เครื่องไม่ต้องมี Python

- ติดตั้งให้ผู้ใช้คนเดียว ไม่ต้องใช้สิทธิ์ admin ลงที่ `%LOCALAPPDATA%\Programs\HomePod Link`
- ระหว่างติดตั้งเลือกได้ว่าจะสร้างไอคอนบนเดสก์ท็อปไหม และจะเปิดแอปพร้อม Windows ไหม (เลือกไว้ให้แล้ว)
- ครั้งแรกที่เชื่อมต่อ Windows Firewall อาจถามสิทธิ์ ให้กด **อนุญาต** (อย่างน้อยเครือข่ายส่วนตัว) ไม่งั้นอาจส่งเสียงไม่ได้
- อัปเดตเวอร์ชัน: รัน setup.exe ตัวใหม่ทับได้เลย ถ้าแอปเปิดอยู่ ตัวติดตั้งจะขอให้ปิดก่อน (คลิกขวาที่ไอคอน → ออก)
- ถอนการติดตั้ง: Settings → Apps หรือ "Uninstall HomePod Link" ใน Start Menu การตั้งค่าใน `%USERPROFILE%\.homepod-link\` จะยังอยู่ ลบเองได้ถ้าไม่ใช้แล้ว

### แบบที่ 2: จากซอร์สโค้ด (สำหรับนักพัฒนา)

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

## ใช้งาน: แอป tray (แนะนำ)

- ติดตั้งด้วย setup.exe: เปิด **HomePod Link** จาก Start Menu
- จากซอร์สโค้ด: `.\.venv\Scripts\homepod-tray.exe`

ไอคอน **AirPlay** จะขึ้นข้างนาฬิกา (อาจอยู่ในลูกศร ^) ปรับสีขาว/เข้มตามธีม Taskbar ของ Windows (Dark/Light) อัตโนมัติ พร้อมจุดสถานะมุมขวาล่าง: ไม่มีจุด = ยังไม่ต่อ, จุดเหลือง = กำลังต่อ, จุดเขียว = กำลังส่งเสียง

- **คลิกซ้ายที่ไอคอน** เปิด/ปิด **แผงควบคุมแบบ Flyout**:
  - **2 ธีมให้สลับ:** **Liquid Glass** (ค่าเริ่มต้น — ขอบโค้งโปร่งแสง ลากซ้าย-ขวาบนแถบชื่อลำโพงเพื่อปรับเสียงได้เลย, กดวงกลม `✓`/`○` เพื่อต่อ/ตัด) และ **Win11 Dark** (การ์ดพร้อมปุ่ม `▶`/`■` + แถบเสียง + ปุ่ม `Mute`)
  - แสดง **IP และรุ่นลำโพง** บนแต่ละรายการ
  - แถบเลือก **ความหน่วง (Latency)**: `~150 ms`, `~400 ms`, `2s (ปกติ)` — สลับขณะสตรีมได้ทันที
  - ปุ่มลัดตั้งค่าพร้อมไอคอน: **ปิดเสียงคอม**, **เชื่อมอัตโนมัติ**, **เปิดพร้อมเครื่อง**
  - หน้าตั้งค่าเพิ่มเติม (`⚙`): สลับธีม (**Liquid Glass** / **Win11 Dark**), สลับภาษา (**ไทย / English / 中文**), แสดงอุปกรณ์ AirPlay ทั้งหมด, ทดสอบเสียง (Tone), เปิดโฟลเดอร์ Log
- **คลิกขวา** เปิดเมนูแบบดั้งเดิม (เลือกลำโพง, ค้นหาใหม่, ปรับระดับเสียง, ตัวเลือก, ออก) ยังใช้งานได้ครบเหมือนเดิม
- ถ้าการเชื่อมต่อหลุด แอปจะต่อใหม่เองทุก 3 วินาที
- เปิดได้ทีละตัวเท่านั้น ถ้าเปิดซ้ำ ตัวที่สองจะปิดตัวเองทันที (รวมถึงตัวจาก setup.exe กับตัวจาก `.venv` ด้วย)

การตั้งค่าและ log อยู่ที่ `%USERPROFILE%\.homepod-link\` (`settings.json`, `tray.log`) ใช้ร่วมกันทั้งตัวติดตั้งและตัวจากซอร์สโค้ด

## ใช้งาน: บรรทัดคำสั่ง

ตัวจาก setup.exe ใช้ `"%LOCALAPPDATA%\Programs\HomePod Link\homepod.exe"` แทน `.\.venv\Scripts\homepod.exe`

```powershell
.\.venv\Scripts\homepod.exe scan                 # หา HomePod ในวงแลน
.\.venv\Scripts\homepod.exe tone                 # เสียงทดสอบ 2 วินาที
.\.venv\Scripts\homepod.exe play song.mp3        # เล่นไฟล์ WAV/MP3/FLAC/OGG
.\.venv\Scripts\homepod.exe live                 # ส่งเสียงทั้งเครื่อง กด Ctrl+C เพื่อหยุด
```

ตัวเลือกร่วม (ใส่**ก่อน**ชื่อคำสั่ง เช่น `homepod --timeout 5 scan`): `--name "Living Room"` (จำเป็นเมื่อมีหลายตัว ใส่ IP ก็ได้), `--timeout 5`, `--all`
ตัวเลือกของ `tone` / `play` / `live`: `--volume 0-100` ถ้าไม่ใส่จะใช้ระดับเสียงเดิมของลำโพง

## สร้างตัวติดตั้ง (setup.exe)

ต้องมี venv ตามแบบที่ 2 และ Inno Setup 6 (`winget install JRSoftware.InnoSetup`)

```powershell
.\packaging\build.ps1      # ได้ packaging\dist\HomePodLink-Setup-<version>.exe
```

- สคริปต์จะสร้างไอคอน → แพ็กแอปด้วย PyInstaller (`packaging\dist\HomePodLink\`) → ทำตัวติดตั้งด้วย Inno Setup
- ได้ 2 โปรแกรมในโฟลเดอร์เดียว: `HomePodLink.exe` (แอป tray ไม่มีหน้าต่าง console) และ `homepod.exe` (บรรทัดคำสั่ง)
- เปลี่ยนเวอร์ชันที่ `version` ใน `pyproject.toml` แล้ว build ใหม่ ชื่อไฟล์และเวอร์ชันในตัวติดตั้งจะตามให้เอง
- ทดสอบตัวที่แพ็กแล้วแบบเร็ว ๆ: `.\packaging\dist\HomePodLink\homepod.exe --timeout 4 scan`
- ถ้าเพิ่ม dependency ที่ import แบบไดนามิก อาจต้องเพิ่มใน `packaging\homepod-link.spec` (ดู `collect_all` / `hiddenimports`) ไม่งั้น exe จะพังตอนรันแม้เทสต์ผ่าน

| ไฟล์ใน `packaging\` | หน้าที่ |
| --- | --- |
| `build.ps1` | สั่ง build ทั้งหมด |
| `homepod-link.spec` | ค่า PyInstaller |
| `installer.iss` | ค่า Inno Setup (shortcut, เปิดพร้อม Windows, ถอนการติดตั้ง) |
| `make_icon.py` | สร้าง `.ico` จากไอคอนเดียวกับที่ tray ใช้ |
| `tray_entry.py`, `cli_entry.py` | จุดเริ่มโปรแกรมสำหรับ PyInstaller |

## เทสต์

```powershell
.\.venv\Scripts\python.exe -m pytest             # ออฟไลน์ ไม่ต้องมี HomePod
.\.venv\Scripts\python.exe -m pytest --homepod   # รวมเทสต์กับ HomePod จริง (มีเสียงเบา ๆ 1.5 วินาที)
```

## ข้อจำกัด

- ค่าเริ่มต้น `2s (ปกติ)` เสียงหน่วงประมาณ 2 วินาทีตามธรรมชาติของ AirPlay; สามารถสลับเป็นโหมด `~150 ms` หรือ `~400 ms` ในแผงควบคุมเพื่อลดความหน่วงได้ (ความหน่วงจริงและความนิ่งขึ้นอยู่กับสัญญาณ Wi-Fi และ jitter buffer ของ HomePod)
- คำสั่ง `homepod live` ยังมีเสียงออกลำโพงของ PC ด้วย (แอป tray ปิดเสียง PC ให้)
- หนึ่งรอบสตรีมได้นานสุดราว 6.7 ชั่วโมง แอป tray จะต่อใหม่เองโดยเสียงขาดไปไม่กี่วินาที
- ถ้าแอป tray ถูกปิดแบบบังคับ (เช่น End task) ระหว่างเชื่อมต่อ ลำโพง PC อาจค้างปิดเสียง ให้เปิดเสียงเองจากไอคอนลำโพงของ Windows
- HomePod ต้องตั้ง "อนุญาตการเข้าถึงลำโพง" เป็น "ทุกคนในเครือข่ายเดียวกัน" ในแอป Home (ถ้าเชื่อมต่อไป Mac ให้เปิด AirPlay Receiver และตั้งเป็น "Anyone on the same network" โดยปิดรหัสผ่าน)
- ส่งเสียงทางเดียวผ่าน AirPlay 2 (ทีละ 1 อุปกรณ์) — ยังไม่รองรับ Multi-Room / Stereo Pair และไม่สามารถใช้ไมโครโฟนของ HomePod เป็นไมค์ให้ Windows ได้ (ข้อจำกัดของโปรโตคอล Apple AirPlay)
- ต้องใช้ `srptools<2` (กำหนดไว้ใน `pyproject.toml` แล้ว) ไม่งั้น pairing จะล้มเหลว
- ถ้าแอป tray จาก `.venv` เปิดอยู่ `pip install -e .` จะติดตั้งทับไม่ได้ (ไฟล์ถูกใช้งานอยู่) ให้ปิดแอปก่อน
- ตัวติดตั้งยังไม่ได้ลงลายเซ็นดิจิทัล Windows SmartScreen อาจเตือน ให้กด "More info" → "Run anyway"

## บันทึกการเปลี่ยนแปลง

### 2026-12-17 (v0.2.1)
- เพิ่มระบบ **One-Click Update Check** จาก GitHub Releases (`manoonpan/homepod-link`) — แสดงปุ่มแจ้งเตือน `↑ vX.Y.Z` มุมขวาล่างและปุ่ม **เช็กอัปเดต** ในหน้า `⚙` กดแล้วโหลดตัวติดตั้ง เปิดรัน และปิดแอปเก่าให้อัตโนมัติ

### 2026-12-17 (v0.2.0)
- เพิ่มแผงควบคุมแบบ Flyout (เปิดด้วยคลิกซ้ายที่ไอคอน tray; เมนูคลิกขวาเดิมยังอยู่ครบ) รองรับ 2 ธีม: **Liquid Glass** (ขอบโค้ง 2x anti-aliased + แคปซูลลากปรับเสียงบนชื่อลำโพง) และ **Win11 Dark**
- เพิ่มระบบสลับภาษา **ไทย / English / 中文** และปุ่มลัดตั้งค่าพร้อมไอคอน (**ปิดเสียงคอม**, **เชื่อมอัตโนมัติ**, **เปิดพร้อมเครื่อง**)
- แสดง **IP และรุ่นลำโพง** บนรายการลำโพง, เพิ่มสวิตช์แสดงอุปกรณ์ AirPlay ทั้งหมด, ปุ่มทดสอบเสียง (Tone) และปุ่มเปิดโฟลเดอร์ Log
- เพิ่ม **Latency Mode** (`~150 ms` / `~400 ms` / `2s (ปกติ)`) พร้อม `DirectPcmAudioSource` ที่บายพาส buffer ซ้ำซ้อนใน `pyatv` เพื่อลดความหน่วงเวลาดูวิดีโอ
- เปลี่ยนไอคอน tray เป็น **AirPlay Native** ที่สลับสีขาว/เข้มตาม Windows Dark/Light Mode อัตโนมัติ และล็อกขอบหน้าต่าง Flyout ไม่ให้ทับ Taskbar
- อัปเดตตัวติดตั้ง `HomePodLink-Setup-0.2.0.exe` (เพิ่ม `[InstallDelete]` ล้าง `_internal` เก่าตอนอัปเดตทับ และใส่เครดิตผู้พัฒนา `autonuk`)
- เพิ่มตัวติดตั้ง `HomePodLink-Setup-<version>.exe` (PyInstaller + Inno Setup) ใช้ได้โดยไม่ต้องมี Python
- เพิ่มสคริปต์ `packaging\build.ps1` และ optional dependency `build` ใน `pyproject.toml`
- แก้ "เปิดแอปพร้อม Windows" ให้ใช้กับตัวที่ติดตั้งจาก setup.exe ได้ (ก่อนหน้านี้จะเขียนคำสั่ง `-m homepod_link.tray` ผิดลง registry)

---

พัฒนาโดย **[autonuk](https://github.com/manoonpan)** · MIT License
