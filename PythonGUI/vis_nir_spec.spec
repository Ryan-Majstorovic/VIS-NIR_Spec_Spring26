# -*- mode: python ; coding: utf-8 -*-

import os

# Let PyInstaller own the build log. Kivy's default logger resets the root level.
os.environ["KIVY_LOG_MODE"] = "PYTHON"
os.environ["KIVY_NO_FILELOG"] = "1"

from kivy.tools.packaging.pyinstaller_hooks import hookspath, runtime_hooks

datas = [
    ("assets/vis-nir.png", "assets"),
    ("configs/default_user.json", "configs"),
    ("configs/default_calibration.json", "configs"),
]
# get_deps_minimal probes the window provider by opening a GL context on the
# build machine. Bundle the Windows release providers without starting them.
providers = [
    "kivy.core.clipboard.clipboard_winctypes",
    "kivy.core.image.img_dds",
    "kivy.core.image.img_sdl2",
    "kivy.core.image.img_tex",
    "kivy.core.text.text_sdl2",
    "kivy.core.window.window_sdl2",
]
windows_dlls = []
if os.name == "nt":
    from kivy_deps import angle, glew, sdl2
    # win32file loads this dynamically when the Kivy picker reads file timestamps.
    providers.append("win32timezone")
    windows_dlls = [Tree(path) for path in dict.fromkeys(angle.dep_bins + glew.dep_bins + sdl2.dep_bins)]

a = Analysis(
    ["desktop_app.py"],
    pathex=["."],
    datas=datas,
    binaries=[],
    hiddenimports=providers,
    hookspath=hookspath(),
    hooksconfig={},
    runtime_hooks=runtime_hooks(),
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="VISNIRSpectrometer",
    icon="assets/vis-nir.ico",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    *windows_dlls,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="VISNIRSpectrometer",
)
