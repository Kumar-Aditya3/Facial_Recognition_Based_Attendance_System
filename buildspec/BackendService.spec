# -*- mode: python ; coding: utf-8 -*-


from pathlib import Path

# NOTE: PyInstaller executes spec files via exec(); __file__ is not defined.
# SPECPATH is provided by PyInstaller and points to the spec directory.
SPEC_DIR = Path(SPECPATH).resolve()
ROOT = SPEC_DIR.parent
SRC_DIR = ROOT / "source_code"

a = Analysis(
    [str(SRC_DIR / "backend_runner.py")],
    pathex=[str(SRC_DIR)],
    binaries=[],
    datas=[],
    hiddenimports=['api.main', 'core_engine.attendance', 'core_engine.vector_db'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['torch', 'torchvision', 'torchaudio', 'tensorflow', 'tf_keras', 'keras', 'matplotlib', 'pandas', 'scipy', 'sklearn', 'skimage', 'jax', 'jaxlib', 'numba', 'pyarrow', 'nltk', 'sympy', 'pytest'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='BackendService',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
