# build.py
# 用于打包消消乐游戏的脚本

import os
import subprocess
import shutil
import sys


def build_exe():
    """使用 PyInstaller 构建 exe 文件"""

    print("开始构建消消乐游戏 exe 文件...")

    # 确保在正确的目录
    script_dir = os.path.dirname(os.path.abspath(__file__))
    os.chdir(script_dir)

    # PyInstaller 命令
    cmd = [
        "pyinstaller",
        "--onefile",  # 打包成单个exe文件
        "--windowed",  # 不显示控制台窗口
        "--name=消消乐游戏",  # 输出文件名
        "--icon=assets/images/foods/shrimp.png",  # 图标（如果有ico文件更好）
        "--add-data=assets;assets",  # 包含资源文件夹
        "--hidden-import=pyglet",  # 确保包含 pyglet
        "--hidden-import=cocos",  # 确保包含 cocos2d
        "--hidden-import=OpenGL",  # 可能需要的 OpenGL 库
        "--hidden-import=OpenGL.GL",
        "--distpath=dist",  # 输出目录
        "消消乐.py",  # 主程序文件
    ]

    try:
        # 运行 PyInstaller
        print("正在执行 PyInstaller...")
        result = subprocess.run(cmd, check=True, capture_output=True, text=True)
        print("PyInstaller 执行成功！")
        print(result.stdout)

        # 检查输出文件
        exe_path = os.path.join("dist", "消消乐游戏.exe")
        if os.path.exists(exe_path):
            file_size = os.path.getsize(exe_path) / (1024 * 1024)  # MB
            print("\n✅ 构建成功！")
            print(f"📁 输出文件: {exe_path}")
            print(f"📊 文件大小: {file_size:.1f} MB")

            # 清理临时文件
            if os.path.exists("build"):
                shutil.rmtree("build")
                print("🧹 已清理临时文件")

            print(f"\n🎮 你可以直接运行 {exe_path} 来启动游戏！")
        else:
            print("❌ 构建失败：找不到输出文件")

    except subprocess.CalledProcessError as e:
        print(f"❌ PyInstaller 执行失败：{e}")
        print(f"错误输出：{e.stderr}")
        return False
    except FileNotFoundError:
        print("❌ 找不到 PyInstaller，请先安装：pip install pyinstaller")
        return False

    return True


def install_dependencies():
    """安装依赖"""
    print("正在安装依赖...")
    try:
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "-r", "requirements.txt"],
            check=True,
        )
        print("✅ 依赖安装完成")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ 依赖安装失败：{e}")
        return False


if __name__ == "__main__":
    print("=" * 50)
    print("🎮 消消乐游戏打包工具")
    print("=" * 50)

    # 检查文件
    if not os.path.exists("消消乐.py"):
        print("❌ 找不到主程序文件 消消乐.py")
        sys.exit(1)

    if not os.path.exists("assets"):
        print("❌ 找不到资源文件夹 assets")
        sys.exit(1)

    # 安装依赖
    if not install_dependencies():
        sys.exit(1)

    # 构建 exe
    if build_exe():
        print("\n🎉 打包完成！")
    else:
        print("\n💥 打包失败")
        sys.exit(1)
