# PyInstaller spec: one folder with the tray app (HomePodLink.exe) and the
# command-line tool (homepod.exe) sharing the same libraries.
# Build with packaging\build.ps1, not directly.
from PyInstaller.utils.hooks import collect_all

HERE = SPECPATH
ICON = f"{HERE}\\build\\homepod-link.ico"

datas, binaries, hiddenimports = [], [], ["pystray._win32"]
# pyatv loads protocols and protobuf modules dynamically; miniaudio and
# pycaw/comtypes ship compiled parts and COM type info.
for package in ("pyatv", "miniaudio", "pycaw", "comtypes"):
    d, b, h = collect_all(package)
    datas += d
    binaries += b
    hiddenimports += h
# comtypes ships its own test suite; leave it out.
datas = [(src, dest) for src, dest in datas if not dest.replace("/", "\\").startswith("comtypes\\test")]
hiddenimports = [name for name in hiddenimports if not name.startswith("comtypes.test")]

common = dict(
    pathex=[f"{HERE}\\..\\src"],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["numpy", "pytest", "comtypes.test"],
)
tray_a = Analysis([f"{HERE}\\tray_entry.py"], **common)
cli_a = Analysis([f"{HERE}\\cli_entry.py"], **common)

tray_exe = EXE(
    PYZ(tray_a.pure),
    tray_a.scripts,
    exclude_binaries=True,
    name="HomePodLink",
    console=False,
    icon=ICON,
)
cli_exe = EXE(
    PYZ(cli_a.pure),
    cli_a.scripts,
    exclude_binaries=True,
    name="homepod",
    console=True,
    icon=ICON,
)
COLLECT(
    tray_exe,
    tray_a.binaries,
    tray_a.datas,
    cli_exe,
    cli_a.binaries,
    cli_a.datas,
    name="HomePodLink",
)
