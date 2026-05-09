@echo off
echo ========================================
echo     消消乐游戏打包工具
echo ========================================
echo.

echo 正在检查环境...
python --version
if %errorlevel% neq 0 (
    echo 错误：未找到 Python，请先安装 Python
    pause
    exit /b 1
)

echo.
echo 正在安装依赖...
pip install -r requirements.txt
if %errorlevel% neq 0 (
    echo 警告：依赖安装可能有问题，继续尝试打包...
)

echo.
echo 正在打包游戏...
pyinstaller --onefile --windowed --name=消消乐游戏 --add-data=assets;assets --hidden-import=pyglet --hidden-import=cocos 消消乐.py

if %errorlevel% equ 0 (
    echo.
    echo ========================================
    echo     打包成功！
    echo ========================================
    echo 游戏文件位于: dist\消消乐游戏.exe
    echo 你可以将整个 dist 文件夹分享给其他人
    echo.
    
    if exist "build" (
        echo 正在清理临时文件...
        rmdir /s /q build
    )
    
    echo 按任意键打开输出文件夹...
    pause >nul
    explorer dist
) else (
    echo.
    echo 打包失败，请检查错误信息
    pause
)
