# -*- mode: python ; coding: utf-8 -*-

import os

block_cipher = None

# 当前目录
current_dir = os.getcwd()

a = Analysis(
    ['消消乐.py'],
    pathex=[current_dir],
    binaries=[],
    datas=[
        ('assets', 'assets'),  # 包含所有资源文件
    ],
    hiddenimports=[
        'cocos',
        'cocos.director',
        'cocos.scene',
        'cocos.layer',
        'cocos.sprite',
        'cocos.text',
        'cocos.actions',
        'cocos.scenes.transitions',
        'pyglet',
        'pyglet.gl',
        'pyglet.window',
        'pyglet.image',
        'pyglet.font',
        'pyglet.media',
        'OpenGL',
        'OpenGL.GL',
        'OpenGL.arrays',
        'logging',
        'random',
        'os',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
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
    name='消消乐游戏',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,  # 不显示控制台
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='assets/images/foods/shrimp.png'  # 如果有 .ico 文件会更好
)
