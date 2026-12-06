# -*- mode: python ; coding: utf-8 -*-
import os
import customtkinter

# Находим путь к установленной библиотеке customtkinter для сборки ресурсов
customtkinter_path = os.path.dirname(customtkinter.__file__)

a = Analysis(
    ['SmartSorterPro.py'],
    pathex=[],
    binaries=[],
    datas=[(os.path.join(customtkinter_path, 'assets'), 'customtkinter/assets')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    # Исключаем ненужные модули для уменьшения размера
    # ВНИМАНИЕ: customtkinter использует urllib, http, email, html — НЕ исключать!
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
    optimize=2,  # Максимальная оптимизация байткода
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
    console=False,  # Без консольного окна (GUI-only)
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='icon.ico',  # Иконка приложения
)
