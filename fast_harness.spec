# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 打包配置：onedir 模式。"""

from PyInstaller.utils.hooks import collect_data_files

# 前端 build 产物（server.py 在打包模式下从 _MEIPASS/frontend/dist 读取）
datas = [('frontend/dist', 'frontend/dist')]
# markitdown 依赖的 magika 需要其模型数据文件
datas += collect_data_files('magika')
binaries = []

hiddenimports = [
    # uvicorn 动态导入的子模块
    'uvicorn.logging', 'uvicorn.loops', 'uvicorn.loops.auto',
    'uvicorn.protocols', 'uvicorn.protocols.http', 'uvicorn.protocols.http.auto',
    'uvicorn.protocols.websockets', 'uvicorn.protocols.websockets.auto',
    'uvicorn.lifespan', 'uvicorn.lifespan.on',
    # 动态 venv 需要的 stdlib
    'venv', 'ensurepip',
    # mcp 直接使用到的子模块
    'mcp', 'mcp.client.stdio', 'mcp.shared',
    'playwright.async_api',
]

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['tkinter'],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='fast-harness',
    icon='fast-harness.ico',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,  # 打包调试阶段保留控制台；正式发布可改 False
    disable_windowed_traceback=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name='fast-harness',
)
