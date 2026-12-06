# -*- mode: python ; coding: utf-8 -*-
"""
SmartSorterPro v3 — spec для сборки PyInstaller.

Сборка: pyinstaller SmartSorterPro.spec
"""
import os
import customtkinter

# Находим путь к установленной библиотеке customtkinter для сборки ресурсов
customtkinter_path = os.path.dirname(customtkinter.__file__)

a = Analysis(
    ['SmartSorterPro_v3/main.py'],
    pathex=['SmartSorterPro_v3'],
    binaries=[],
    datas=[
        (os.path.join(customtkinter_path, 'assets'), 'customtkinter/assets'),
        ('SmartSorterPro_v3/config.json', '.'),
    ],
    hiddenimports=[
        'PIL',
        'PIL.ExifTags',
        'PIL.Image',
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
        'xmlrpc',
        'pydoc',
        'test',
        'inspect',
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
    icon='icon.ico',
)
