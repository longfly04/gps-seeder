#!/usr/bin/env python3
"""
开机自检模块测试脚本
验证开机自检功能的正确性
"""
import sys
import os
import logging
from pathlib import Path

# 添加项目路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from src.core.config import init_config
from src.core.startup_check import StartupChecker


def test_startup_check():
    """测试开机自检功能"""
    print("=" * 60)
    print("GPS播种机开机自检功能测试")
    print("=" * 60)
    
    try:
        # 1. 初始化配置
        print("\n1. 初始化系统配置...")
        config = init_config()
        print("✓ 配置初始化成功")
        
        # 2. 创建开机自检器
        print("\n2. 创建开机自检器...")
        checker = StartupChecker(config)
        print("✓ 自检器创建成功")
        
        # 3. 执行完整自检
        print("\n3. 执行系统自检...")
        print("-" * 40)
        
        # 执行各个检查项目
        check_items = [
            ("系统环境检查", checker._check_system_environment),
            ("配置文件检查", checker._check_configuration),
            ("目录结构检查", checker._check_directories),
            ("依赖库检查", checker._check_dependencies),
            ("硬件接口检查", checker._check_hardware_interfaces),
            ("传感器连接检查", checker._check_sensor_connections),
            ("通信接口检查", checker._check_communication),
            ("性能基准检查", checker._check_performance_benchmarks),
        ]
        
        total_passed = 0
        total_checks = len(check_items)
        
        for check_name, check_func in check_items:
            try:
                print(f"正在执行: {check_name}...")
                result = check_func()
                
                status = "✓ 通过" if result.passed else "✗ 失败"
                print(f"  {status}: {result.message}")
                
                if result.passed:
                    total_passed += 1
                    
            except Exception as e:
                print(f"  ✗ 异常: {str(e)}")
        
        print("-" * 40)
        
        # 4. 显示测试结果
        print(f"\n4. 自检结果汇总:")
        print(f"   总检查项: {total_checks}")
        print(f"   通过项数: {total_passed}")
        print(f"   失败项数: {total_checks - total_passed}")
        print(f"   通过率: {total_passed/total_checks*100:.1f}%")
        
        if total_passed == total_checks:
            print("\n🎉 所有检查项目均通过！系统可以正常启动。")
            return True
        else:
            print(f"\n⚠️  有 {total_checks - total_passed} 项检查失败，请检查系统配置。")
            return False
            
    except Exception as e:
        print(f"\n❌ 测试过程中出现异常: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_individual_checks():
    """测试各个检查功能"""
    print("\n" + "=" * 60)
    print("详细功能测试")
    print("=" * 60)
    
    try:
        config = init_config()
        checker = StartupChecker(config)
        
        # 测试系统环境检查
        print("\n测试1: 系统环境检查")
        result = checker._check_system_environment()
        print(f"结果: {result}")
        
        # 测试配置检查
        print("\n测试2: 配置文件检查")
        result = checker._check_configuration()
        print(f"结果: {result}")
        
        # 测试目录检查
        print("\n测试3: 目录结构检查")
        result = checker._check_directories()
        print(f"结果: {result}")
        
        return True
        
    except Exception as e:
        print(f"详细测试失败: {e}")
        return False


def test_report_generation():
    """测试报告生成功能"""
    print("\n" + "=" * 60)
    print("报告生成测试")
    print("=" * 60)
    
    try:
        config = init_config()
        checker = StartupChecker(config)
        
        # 执行一个简单的检查
        result = checker._check_system_environment()
        checker.results.append(result)
        
        # 生成报告
        report = checker.get_report()
        print("生成的报告内容:")
        print("-" * 40)
        print(report)
        print("-" * 40)
        
        # 保存报告
        checker.save_report("test_startup_report.txt")
        print("✓ 报告已保存到 test_startup_report.txt")
        
        return True
        
    except Exception as e:
        print(f"报告生成测试失败: {e}")
        return False


def main():
    """主测试函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='开机自检模块测试')
    parser.add_argument('--full', action='store_true', help='运行完整测试')
    parser.add_argument('--individual', action='store_true', help='测试各个检查功能')
    parser.add_argument('--report', action='store_true', help='测试报告生成')
    
    args = parser.parse_args()
    
    success = True
    
    if args.full:
        success = test_startup_check()
    elif args.individual:
        success = test_individual_checks()
    elif args.report:
        success = test_report_generation()
    else:
        # 默认运行完整测试
        success = test_startup_check()
        
        # 询问是否运行其他测试
        try:
            choice = input("\n是否运行详细功能测试？(y/n): ").lower().strip()
            if choice in ['y', 'yes']:
                test_individual_checks()
                
            choice = input("是否测试报告生成功能？(y/n): ").lower().strip()
            if choice in ['y', 'yes']:
                test_report_generation()
        except KeyboardInterrupt:
            print("\n测试被用户中断")
    
    if success:
        print("\n🎉 测试完成！")
        return 0
    else:
        print("\n❌ 测试失败！")
        return 1


if __name__ == '__main__':
    sys.exit(main())