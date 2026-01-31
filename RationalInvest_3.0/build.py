#!/usr/bin/env python3
"""
RationalInvest Nuitka 打包脚本
==============================

解决 cryptography 库动态链接问题的完整打包方案

使用方法:
  python build.py [--onefile] [--debug]

常见问题处理:
1. cryptography 动态库缺失
   - Windows: 需要包含 _rust.pyd
   - Linux/macOS: 需要包含 .so 文件

2. keyring 后端问题
   - 确保包含 keyring.backends 子包

3. PyQt6 插件
   - 使用 --enable-plugin=pyqt6
"""

import os
import sys
import shutil
import platform
import subprocess
from pathlib import Path


# 配置
APP_NAME = "RationalInvest"
VERSION = "1.0.0"
MAIN_SCRIPT = "main.py"
ICON_FILE = "assets/icon.ico"  # Windows 图标


def find_site_packages() -> Path:
    """查找 site-packages 目录"""
    for path in sys.path:
        p = Path(path)
        if p.name == 'site-packages' and p.exists():
            return p
    raise RuntimeError("无法找到 site-packages 目录")


def find_cryptography_binaries(site_packages: Path) -> list:
    """查找 cryptography 库的二进制文件"""
    crypto_path = site_packages / 'cryptography'
    if not crypto_path.exists():
        return []
    
    binaries = []
    
    # 查找 .pyd (Windows) 或 .so (Linux/macOS) 文件
    patterns = ['*.pyd', '*.so', '*.dylib']
    for pattern in patterns:
        for f in crypto_path.rglob(pattern):
            # 计算相对路径
            rel_path = f.relative_to(site_packages)
            binaries.append((str(f), str(rel_path.parent)))
    
    # 特别处理 _rust 模块
    rust_paths = [
        crypto_path / 'hazmat' / 'bindings' / '_rust.pyd',
        crypto_path / 'hazmat' / 'bindings' / '_rust.abi3.so',
        crypto_path / 'hazmat' / 'bindings' / '_rust.cpython-311-x86_64-linux-gnu.so',
    ]
    
    for rust_path in rust_paths:
        if rust_path.exists() and str(rust_path) not in [b[0] for b in binaries]:
            rel_path = rust_path.relative_to(site_packages)
            binaries.append((str(rust_path), str(rel_path.parent)))
    
    return binaries


def build_nuitka_command(onefile: bool = False, debug: bool = False) -> list:
    """构建 Nuitka 命令"""
    cmd = [
        sys.executable, '-m', 'nuitka',
        '--standalone',
    ]
    
    if onefile:
        cmd.append('--onefile')
    
    # PyQt6 插件
    cmd.append('--enable-plugin=pyqt6')
    
    # 包含必要的包
    packages = [
        'cryptography',
        'cryptography.hazmat',
        'cryptography.hazmat.bindings',
        'cryptography.hazmat.primitives',
        'cffi',
        'keyring',
        'keyring.backends',
        'PyQt6',
        'pandas',
        'requests',
        'sqlite3',
    ]
    
    for pkg in packages:
        cmd.append(f'--include-package={pkg}')
    
    # 处理 cryptography 动态库
    site_packages = find_site_packages()
    crypto_binaries = find_cryptography_binaries(site_packages)
    
    for src, dest in crypto_binaries:
        cmd.append(f'--include-data-files={src}={dest}/')
    
    # 包含数据目录
    cmd.append('--include-data-dir=storage=storage')
    
    # 输出配置
    cmd.append(f'--output-filename={APP_NAME}')
    cmd.append(f'--output-dir=dist')
    
    # Windows 图标
    if platform.system() == 'Windows' and Path(ICON_FILE).exists():
        cmd.append(f'--windows-icon-from-ico={ICON_FILE}')
        cmd.append('--windows-console-mode=disable')  # 隐藏控制台
    
    # macOS 配置
    if platform.system() == 'Darwin':
        cmd.append('--macos-create-app-bundle')
        cmd.append(f'--macos-app-name={APP_NAME}')
    
    # 调试模式
    if debug:
        cmd.append('--debug')
    else:
        cmd.append('--lto=yes')  # 链接时优化
        cmd.append('--python-flag=no_site')
    
    # 主脚本
    cmd.append(MAIN_SCRIPT)
    
    return cmd


def clean_dist():
    """清理旧的构建文件"""
    dist_dir = Path('dist')
    if dist_dir.exists():
        shutil.rmtree(dist_dir)
    
    build_dir = Path('main.build')
    if build_dir.exists():
        shutil.rmtree(build_dir)
    
    build_dir = Path('main.dist')
    if build_dir.exists():
        shutil.rmtree(build_dir)


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='RationalInvest 打包脚本')
    parser.add_argument('--onefile', action='store_true', help='打包为单文件')
    parser.add_argument('--debug', action='store_true', help='调试模式')
    parser.add_argument('--clean', action='store_true', help='仅清理构建文件')
    parser.add_argument('--show-command', action='store_true', help='仅显示命令，不执行')
    args = parser.parse_args()
    
    print(f"RationalInvest 打包脚本")
    print(f"Python: {sys.version}")
    print(f"平台: {platform.system()} {platform.machine()}")
    print()
    
    # 清理
    if args.clean:
        print("清理构建文件...")
        clean_dist()
        print("完成")
        return 0
    
    # 检查 Nuitka
    try:
        subprocess.run([sys.executable, '-m', 'nuitka', '--version'],
                      capture_output=True, check=True)
    except (subprocess.CalledProcessError, FileNotFoundError):
        print("错误: 未安装 Nuitka")
        print("请运行: pip install nuitka ordered-set")
        return 1
    
    # 构建命令
    cmd = build_nuitka_command(args.onefile, args.debug)
    
    print("Nuitka 命令:")
    print(' \\\n  '.join(cmd))
    print()
    
    if args.show_command:
        return 0
    
    # 清理旧构建
    print("清理旧构建文件...")
    clean_dist()
    
    # 执行打包
    print("开始打包...")
    print("=" * 60)
    
    result = subprocess.run(cmd)
    
    print("=" * 60)
    
    if result.returncode == 0:
        print(f"\n✓ 打包成功！")
        print(f"输出目录: dist/")
    else:
        print(f"\n✗ 打包失败 (返回码: {result.returncode})")
    
    return result.returncode


# ============================================================================
# 手动打包命令参考 (当脚本不可用时)
# ============================================================================

MANUAL_COMMANDS = """
# Windows 打包命令
python -m nuitka ^
    --standalone ^
    --onefile ^
    --enable-plugin=pyqt6 ^
    --include-package=cryptography ^
    --include-package=keyring ^
    --include-package=keyring.backends ^
    --include-data-dir=storage=storage ^
    --windows-icon-from-ico=assets/icon.ico ^
    --windows-console-mode=disable ^
    --output-filename=RationalInvest ^
    main.py

# Linux/macOS 打包命令
python -m nuitka \\
    --standalone \\
    --onefile \\
    --enable-plugin=pyqt6 \\
    --include-package=cryptography \\
    --include-package=keyring \\
    --include-data-dir=storage=storage \\
    --output-filename=RationalInvest \\
    main.py

# 如果 cryptography 仍有问题，手动添加二进制文件:
# 1. 找到 cryptography 安装位置:
#    python -c "import cryptography; print(cryptography.__file__)"
# 2. 添加参数:
#    --include-data-files=/path/to/cryptography/hazmat/bindings/_rust.so=cryptography/hazmat/bindings/
"""

if __name__ == '__main__':
    sys.exit(main())
