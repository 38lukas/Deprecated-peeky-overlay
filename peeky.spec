# -*- mode: python ; coding: utf-8 -*-
"""Onefile windowed Peeky.exe. The icon is the tray drawing, written at build time."""

from pathlib import Path

from peeky.app.paths import vendor_bundle
from peeky.tray.icon import write_ico

# SPECPATH is the directory of this file, injected by PyInstaller.
root = Path(SPECPATH)
icon_path = root / "build" / "peeky.ico"
write_ico(icon_path)

datas = [(str(source), dest) for source, dest in vendor_bundle(root / "vendor")]

a = Analysis(
    [str(root / "src" / "peeky" / "__main__.py")],
    pathex=[str(root / "src")],
    binaries=[],
    datas=datas,
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="Peeky",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    uac_admin=True,
    icon=str(icon_path),
)
