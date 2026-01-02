#!/usr/bin/env python3
"""
GPS播种机系统主程序入口
提供完整的系统启动和运行管理功能
"""
import sys
import os
import signal
import time
import logging
import threading
from pathlib import Path
from typing import Optional

# 添加项目路径到Python路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from src.core.config import init_config, get_config
from src.core.exceptions import handle_exception
from src.core.constants import SYSTEM_NAME, SYSTEM_VERSION, SYSTEM_STATE_INIT
from src.core.system_manager import SystemManager
from src.core.startup_check import StartupChecker
from src.ui.main_window import MainWindow
from src.utils.time_utils import get_current_timestamp


class GPSSeederApplication:
    """GPS播种机主应用程序"""
    
    def __init__(self):
        """初始化应用程序"""
        self.logger = None
        self.config = None
        self.system_manager = None
        self.startup_checker = None
        self.main_window = None
        self.is_running = False
        self.startup_time = None
        
        # 信号处理
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
    
    def _signal_handler(self, signum, frame):
        """处理系统信号"""
        if self.logger:
            self.logger.info(f"收到信号 {signum}，开始安全关闭...")
        else:
            print(f"收到信号 {signum}，开始安全关闭...")
        self.shutdown()
        sys.exit(0)
    
    def initialize(self, config_file: Optional[str] = None, skip_startup_check: bool = False) -> bool:
        """初始化系统"""
        try:
            print(f"{SYSTEM_NAME} v{SYSTEM_VERSION} 启动中...")
            self.startup_time = time.time()
            
            # 1. 初始化配置
            print("正在初始化配置...")
            self.config = init_config(config_file)
            self._setup_logging()
            
            # 2. 开机自检
            if not skip_startup_check:
                print("正在进行开机自检...")
                self.startup_checker = StartupChecker(self.config)
                if not self.startup_checker.perform_full_check():
                    print("开机自检失败！")
                    return False
                print("开机自检通过 ✓")
            else:
                print("跳过开机自检")
            
            # 3. 初始化系统管理器
            print("正在初始化系统管理器...")
            self.system_manager = SystemManager(self.config)
            
            # 4. 初始化用户界面
            if self.config.ui.enable_fullscreen:
                print("正在启动图形界面...")
                self.main_window = MainWindow(self.config, self.system_manager)
            
            if self.logger:
                self.logger.info("系统初始化完成")
            else:
                print("系统初始化完成")
            return True
            
        except Exception as e:
            if self.logger:
                self.logger.error(f"系统初始化失败: {e}")
            else:
                print(f"系统初始化失败: {e}")
            return False
    
    def _setup_logging(self):
        """设置日志系统"""
        log_level = getattr(logging, self.config.logging.level.upper(), logging.INFO)
        
        # 创建日志格式
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        
        # 设置根日志记录器
        logging.basicConfig(
            level=log_level,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.StreamHandler(sys.stdout),
                logging.FileHandler(
                    os.path.join(self.config.logs_path, 'system.log'),
                    encoding='utf-8'
                )
            ]
        )
        
        self.logger = logging.getLogger('GPSSeeder')
        if self.logger and hasattr(self.config, 'logging'):
            self.logger.info(f"日志系统初始化完成，级别: {self.config.logging.level}")
    
    def run(self):
        """运行主程序循环"""
        try:
            if not self.is_initialized():
                if self.logger:
                    self.logger.error("系统未初始化，无法运行")
                else:
                    print("系统未初始化，无法运行")
                return False
            
            self.is_running = True
            if self.logger:
                self.logger.info("开始运行主程序")
            else:
                print("开始运行主程序")
            
            # 启动系统管理器
            if self.system_manager:
                self.system_manager.start()
            
            # 启动图形界面（如果启用）
            if self.main_window:
                self.main_window.run()
            else:
                self._run_console_mode()
            
            return True
            
        except Exception as e:
            if self.logger:
                self.logger.error(f"程序运行错误: {e}")
            else:
                print(f"程序运行错误: {e}")
            return False
        finally:
            self.shutdown()
    
    def _run_console_mode(self):
        """控制台模式运行"""
        print("\n" + "="*50)
        print(f"{SYSTEM_NAME} v{SYSTEM_VERSION} 运行中...")
        print("="*50)
        print("可用命令:")
        print("  status  - 查看系统状态")
        print("  config  - 查看配置")
        print("  start   - 开始播种")
        print("  stop    - 停止播种")
        print("  quit    - 退出程序")
        print("="*50)
        
        while self.is_running:
            try:
                command = input("\n请输入命令: ").strip().lower()
                
                if command == "quit":
                    break
                elif command == "status":
                    self._show_status()
                elif command == "config":
                    self._show_config()
                elif command == "start":
                    self._start_seeding()
                elif command == "stop":
                    self._stop_seeding()
                else:
                    print("未知命令，请重新输入")
                    
            except KeyboardInterrupt:
                break
            except Exception as e:
                print(f"命令执行错误: {e}")
    
    def _show_status(self):
        """显示系统状态"""
        try:
            if self.system_manager:
                status = self.system_manager.get_system_status()
                print("\n--- 系统状态 ---")
                for key, value in status.items():
                    print(f"{key}: {value}")
                print("-" * 20)
            else:
                print("系统管理器未初始化")
        except Exception as e:
            print(f"获取系统状态失败: {e}")
    
    def _show_config(self):
        """显示配置信息"""
        try:
            if self.config:
                print("\n--- 配置信息 ---")
                print(f"GPS端口: {self.config.gps.port}")
                print(f"编码器端口: {self.config.encoder.port}")
                print(f"融合算法: {self.config.fusion.method}")
                print(f"默认小区长度: {self.config.seeding.default_plot_length}m")
                print(f"默认播种密度: {self.config.seeding.default_seed_density}粒/米")
                print(f"调试模式: {self.config.system.debug_mode}")
                print("-" * 20)
            else:
                print("配置未初始化")
        except Exception as e:
            print(f"获取配置信息失败: {e}")
    
    def _start_seeding(self):
        """开始播种"""
        try:
            if self.system_manager:
                result = self.system_manager.start_seeding()
                if result:
                    print("开始播种成功")
                else:
                    print("开始播种失败，请检查系统状态")
            else:
                print("系统管理器未初始化")
        except Exception as e:
            print(f"开始播种错误: {e}")
    
    def _stop_seeding(self):
        """停止播种"""
        try:
            if self.system_manager:
                result = self.system_manager.stop_seeding()
                if result:
                    print("停止播种成功")
                else:
                    print("停止播种失败")
            else:
                print("系统管理器未初始化")
        except Exception as e:
            print(f"停止播种错误: {e}")
    
    def is_initialized(self) -> bool:
        """检查是否已初始化"""
        return self.config is not None and self.system_manager is not None
    
    def shutdown(self):
        """关闭应用程序"""
        if self.is_running:
            if self.logger:
                self.logger.info("正在关闭系统...")
            else:
                print("正在关闭系统...")
            self.is_running = False
            
            try:
                # 停止系统管理器
                if self.system_manager:
                    self.system_manager.stop()
                
                # 关闭图形界面
                if self.main_window:
                    self.main_window.close()
                
                # 记录运行时间
                if self.startup_time:
                    runtime = time.time() - self.startup_time
                    if self.logger:
                        self.logger.info(f"系统运行时间: {runtime:.2f}秒")
                    else:
                        print(f"系统运行时间: {runtime:.2f}秒")
                
                if self.logger:
                    self.logger.info("系统关闭完成")
                else:
                    print("系统关闭完成")
                
            except Exception as e:
                if self.logger:
                    self.logger.error(f"关闭系统时出错: {e}")
                else:
                    print(f"关闭系统时出错: {e}")


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='GPS播种机控制系统')
    parser.add_argument('--config', '-c', type=str, help='配置文件路径')
    parser.add_argument('--skip-check', '-s', action='store_true', help='跳过开机自检')
    parser.add_argument('--console', action='store_true', help='强制使用控制台模式')
    parser.add_argument('--debug', '-d', action='store_true', help='启用调试模式')
    
    args = parser.parse_args()
    
    # 创建应用实例
    app = GPSSeederApplication()
    
    # 如果指定了调试模式
    if args.debug:
        os.environ['DEBUG_MODE'] = '1'
    
    # 初始化应用
    if not app.initialize(args.config, args.skip_check):
        print("系统初始化失败，程序退出")
        return 1
    
    # 运行应用
    try:
        success = app.run()
        return 0 if success else 1
    except KeyboardInterrupt:
        print("\n用户中断，程序退出")
        return 0
    except Exception as e:
        print(f"程序运行异常: {e}")
        return 1


if __name__ == '__main__':
    sys.exit(main())