# -*- mode: python ; coding: utf-8 -*-

import sys
sys.setrecursionlimit(5000)

block_cipher = None

a = Analysis(
    ['src/main.py'],
    pathex=['/root/.openclaw/workspace/projects/ai-karaoke'],
    binaries=[],
    datas=[
        ('src/*.py', 'src'),
        ('src/so-vits/*.py', 'src/so-vits'),
    ],
    hiddenimports=[
        'numpy',
        'sounddevice',
        'soundfile',
        'librosa',
        'PyQt6',
        'PyQt6.QtCore',
        'PyQt6.QtGui',
        'PyQt6.QtWidgets',
        'lyrics',
        'playlist',
        'ai_generator',
        'so-vits.inference',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'torch',
        'torchaudio',
        'matplotlib',
        'pandas',
        'scipy',
        'sklearn',
        'PIL',
        'pytest',
        'tkinter',
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='AI跟唱软件',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,
)
