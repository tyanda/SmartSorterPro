# -*- mode: python ; coding: utf-8 -*-

import os
import sys

block_cipher = None

# Корень проекта — директория, где лежит .spec файл
project_root = os.path.abspath(SPECPATH)

a = Analysis(
    ['main.py'],
    pathex=[project_root],
    binaries=[],
    datas=[
        (os.path.join(project_root, 'config.json'), '.'),
        (os.path.abspath(os.path.join(project_root, '..', 'VERSION')), '.'),
    ],
    hiddenimports=[
        'PIL',
        'PIL.ExifTags',
        'PIL.Image',
        'customtkinter',
        'hashlib',
        'logging',
        'threading',
        'tkinter',
        'concurrent',
        'concurrent.futures',
        'json',
        'shutil',
        'datetime',
        're',
        'importlib',
        'importlib.util',
        'subprocess',
        'pathlib',
        'ctypes',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'tkinter.test',
        'unittest',
        'pdb',
        'pycparser',
        'setuptools',
        'pip',
        'distutils',
        'email',
        'http',
        'xml',
        'xmlrpc',
        'pydoc',
        'test',
    ],
    noarchive=False,
    optimize=2,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='SmartSorterPro',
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
