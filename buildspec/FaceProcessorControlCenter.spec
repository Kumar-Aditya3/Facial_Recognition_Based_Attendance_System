# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path

# NOTE: PyInstaller executes spec files via exec(); __file__ is not defined.
# SPECPATH is provided by PyInstaller and points to the spec directory.
SPEC_DIR = Path(SPECPATH).resolve()
ROOT = SPEC_DIR.parent
SRC_DIR = ROOT / "source_code"

a = Analysis(
    [str(SRC_DIR / "desktop_launcher.py")],
    pathex=[str(SRC_DIR)],
    binaries=[],
    datas=[],
    # NOTE: The GUI launcher is frozen; the portable runtime (python_runtime + app_source)
    # runs the backend/monitor. We only need to force-import backend modules so PyInstaller
    # can see dependencies for the "--backend" mode when running unfrozen.
    hiddenimports=["api.main", "core_engine.attendance", "core_engine.vector_db"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='FaceProcessorControlCenter',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='FaceProcessorControlCenter',
)
