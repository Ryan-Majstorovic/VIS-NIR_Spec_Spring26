# -*- mode: python ; coding: utf-8 -*-

import os

# Let PyInstaller own the build log. Kivy's default logger resets the root level.
os.environ["KIVY_LOG_MODE"] = "PYTHON"
os.environ["KIVY_NO_FILELOG"] = "1"

from kivy.tools.packaging.pyinstaller_hooks import get_deps_minimal, hookspath, runtime_hooks

datas = [
    ("configs/default_user.json", "configs"),
    ("configs/default_calibration.json", "configs"),
]
kivy_deps = get_deps_minimal(audio=None, camera=None, spelling=None, video=None)
windows_dlls = []
if os.name == "nt":
    from kivy_deps import angle, glew, sdl2
    windows_dlls = [Tree(path) for path in dict.fromkeys(angle.dep_bins + glew.dep_bins + sdl2.dep_bins)]

a = Analysis(
    ["desktop_app.py"],
    pathex=["."],
    datas=datas,
    binaries=kivy_deps["binaries"],
    hiddenimports=kivy_deps["hiddenimports"],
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
