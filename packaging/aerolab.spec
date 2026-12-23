# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path
from PyInstaller.utils.hooks import collect_all, copy_metadata

ROOT = Path(SPECPATH).resolve().parent

colab_datas, colab_binaries, colab_hidden = collect_all("colab_cli")
keyring_datas, keyring_binaries, keyring_hidden = collect_all("keyring")
rich_datas, rich_binaries, rich_hidden = collect_all("rich")

a = Analysis(
    [str(ROOT / "launcher.py")],
    pathex=[str(ROOT / "backend")],
    binaries=[
        *colab_binaries,
        *keyring_binaries,
        *rich_binaries,
    ],
    datas=[
        (str(ROOT / "frontend" / "dist"), "frontend/dist"),
        (str(ROOT / "assets" / "aerolab.ico"), "assets"),
        *colab_datas,
        *keyring_datas,
        *rich_datas,
        *copy_metadata("google-colab-cli"),
        *copy_metadata("keyring"),
    ],
    hiddenimports=[
        "uvicorn.logging",
        "uvicorn.loops",
        "uvicorn.loops.auto",
        "uvicorn.protocols",
        "uvicorn.protocols.http",
        "uvicorn.protocols.http.auto",
        "uvicorn.lifespan",
        "uvicorn.lifespan.on",
        "app.main",
        *colab_hidden,
        *keyring_hidden,
        *rich_hidden,
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["pytest", "_pytest", "unittest", "doctest"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="AeroLAB",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon=str(ROOT / "assets" / "aerolab.ico"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="AeroLAB",
)
