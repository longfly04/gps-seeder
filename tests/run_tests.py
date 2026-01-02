#!/usr/bin/env python3
"""
GPS播种机系统测试运行脚本
提供便捷的测试执行和报告生成功能
"""
import os
import sys
import argparse
import subprocess
from pathlib import Path


def run_tests(test_type="all", verbose=False, output_dir="test_reports"):
    """运行测试"""
    print(f"GPS播种机系统测试运行器")
    print("=" * 50)
    
    if test_type == "all":
        print("运行完整测试套件...")
        return run_all_tests(verbose, output_dir)
    elif test_type == "unit":
        print("运行单元测试...")
        return run_unit_tests(verbose)
    elif test_type == "integration":
        print("运行集成测试...")
        return run_integration_tests(verbose)
    elif test_type == "performance":
        print("运行性能测试...")
        return run_performance_tests(verbose)
    else:
        print(f"未知的测试类型: {test_type}")
        return False


def run_all_tests(verbose=False, output_dir="test_reports"):
    """运行所有测试并生成报告"""
    try:
        # 使用Python直接运行测试报告生成器
        cmd = [sys.executable, "tests/generate_test_report.py", 
               "--output-dir", output_dir]
        
        if verbose:
            cmd.append("--verbose")
        
        print(f"执行命令: {' '.join(cmd)}")
        
        # 切换到项目根目录
        result = subprocess.run(cmd, cwd=project_root, capture_output=False, text=True)
        
        return result.returncode == 0
        
    except Exception as e:
        print(f"运行测试时出错: {e}")
        return False


def run_unit_tests(verbose=False):
    """运行单元测试"""
    try:
        cmd = [sys.executable, "-m", "unittest", "discover", 
               "tests", "-p", "test_*.py", "-v"]
        
        print(f"执行命令: {' '.join(cmd)}")
        
        # 切换到项目根目录
        result = subprocess.run(cmd, cwd=project_root, capture_output=False, text=True)
        
        return result.returncode == 0
        
    except Exception as e:
        print(f"运行单元测试时出错: {e}")
        return False


def run_integration_tests(verbose=False):
    """运行集成测试"""
    try:
        cmd = [sys.executable, "-m", "unittest", 
               "tests.test_integration", "-v"]
        
        print(f"执行命令: {' '.join(cmd)}")
        
        # 切换到项目根目录
        result = subprocess.run(cmd, cwd=project_root, capture_output=False, text=True)
        
        return result.returncode == 0
        
    except Exception as e:
        print(f"运行集成测试时出错: {e}")
        return False


def run_performance_tests(verbose=False):
    """运行性能测试"""
    try:
        # 直接运行报告生成器的性能测试部分
        cmd = [sys.executable, "tests/generate_test_report.py", 
               "--skip-performance", "false", "--output-dir", "performance_reports"]
        
        print(f"执行命令: {' '.join(cmd)}")
        
        # 切换到项目根目录
        result = subprocess.run(cmd, cwd=project_root, capture_output=False, text=True)
        
        return result.returncode == 0
        
    except Exception as e:
        print(f"运行性能测试时出错: {e}")
        return False


def check_dependencies():
    """检查测试依赖"""
    print("检查测试依赖...")
    
    required_modules = [
        "unittest",
        "datetime",
        "pathlib",
        "json",
        "csv",
        "os",
        "sys",
        "time"
    ]
    
    missing_modules = []
    
    for module in required_modules:
        try:
            __import__(module)
        except ImportError:
            missing_modules.append(module)
    
    if missing_modules:
        print(f"缺少必要的模块: {missing_modules}")
        return False
    
    # 检查项目依赖
    project_dependencies = [
        "src",
        "tests"
    ]
    
    missing_dirs = []
    
    for dep in project_dependencies:
        if not Path(dep).exists():
            missing_dirs.append(dep)
    
    if missing_dirs:
        print(f"缺少必要的目录: {missing_dirs}")
        return False
    
    print("依赖检查通过")
    return True


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='GPS播种机系统测试运行器')
    parser.add_argument('--type', choices=['all', 'unit', 'integration', 'performance'], 
                       default='all', help='测试类型')
    parser.add_argument('--verbose', action='store_true', help='详细输出')
    parser.add_argument('--output-dir', default='test_reports', help='报告输出目录')
    parser.add_argument('--check-deps', action='store_true', help='仅检查依赖')
    
    args = parser.parse_args()
    
    # 设置项目根目录
    global project_root
    project_root = Path(__file__).parent.parent
    
    # 检查依赖
    if not check_dependencies():
        return 1
    
    if args.check_deps:
        print("依赖检查完成")
        return 0
    
    # 运行测试
    success = run_tests(args.type, args.verbose, args.output_dir)
    
    if success:
        print("\n测试运行成功!")
        print(f"请查看 {args.output_dir} 目录中的测试报告")
        return 0
    else:
        print("\n测试运行失败!")
        return 1


if __name__ == '__main__':
    sys.exit(main())