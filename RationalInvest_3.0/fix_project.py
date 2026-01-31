import os
import shutil
import sys
from pathlib import Path

def clean_project():
    print("🚀 开始清理项目...")
    
    base_dir = Path(os.path.dirname(os.path.abspath(__file__)))
    
    # 1. 定义僵尸文件黑名单 (必须删除的文件)
    zombie_files = [
        base_dir / "ui" / "chart_widgets.py",  # 复数名 (旧版)
        base_dir / "ui" / "__init__.py"        # 可能包含旧版导入
    ]
    
    # 2. 定义缓存目录
    cache_dirs = [
        base_dir / "ui" / "__pycache__",
        base_dir / "logic" / "__pycache__",
        base_dir / "data" / "__pycache__",
        base_dir / "utils" / "__pycache__",
        base_dir / "__pycache__"
    ]

    # --- 执行删除 ---
    
    # 删除僵尸文件
    for file_path in zombie_files:
        if file_path.exists():
            try:
                os.remove(file_path)
                print(f"✅ 已删除僵尸文件: {file_path.name}")
            except Exception as e:
                print(f"❌ 删除失败 {file_path.name}: {e}")
        else:
            print(f"⚪ 文件不存在 (干净): {file_path.name}")

    # 删除缓存
    for cache_dir in cache_dirs:
        if cache_dir.exists():
            try:
                shutil.rmtree(cache_dir)
                print(f"🧹 已清理缓存: {cache_dir.name}")
            except Exception as e:
                print(f"❌ 清理缓存失败 {cache_dir.name}: {e}")

    # --- 深度扫描 (防止漏网之鱼) ---
    print("\n🔍 正在扫描是否有残留的 HealthMetrics 引用...")
    found_issue = False
    
    for root, dirs, files in os.walk(base_dir):
        for file in files:
            if file.endswith(".py") and file != "fix_project.py":
                path = Path(root) / file
                try:
                    with open(path, 'r', encoding='utf-8') as f:
                        content = f.read()
                        if "HealthMetrics" in content:
                            # 允许 valuation_engine.py 里的注释，但不允许代码引用
                            if "class HealthMetrics" not in content and "from logic.valuation_engine import HealthMetrics" in content:
                                print(f"⚠️ 警告: 在 {file} 中发现了旧代码引用!")
                                print(f"   请手动检查该文件，删除相关 import 语句。")
                                found_issue = True
                except:
                    pass

    print("-" * 30)
    if not found_issue:
        print("🎉 项目清理完成！应该可以正常启动了。")
        print("请直接运行 launcher.py")
    else:
        print("⚠️ 请根据上方提示修复残留引用后再运行。")

if __name__ == "__main__":
    clean_project()
    input("\n按回车键退出...")