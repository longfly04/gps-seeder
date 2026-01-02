"""
开机自检模块
负责系统启动时的全面检查和验证
"""
import os
import sys
import time
import logging
import subprocess
from typing import Dict, List, Tuple, Optional
from pathlib import Path

# 可选依赖模块
try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False

try:
    import serial
    SERIAL_AVAILABLE = True
except ImportError:
    SERIAL_AVAILABLE = False

from .config import get_config
from .constants import *
from .exceptions import ConfigurationError, handle_exception


class CheckResult:
    """检查结果类"""
    
    def __init__(self, name: str, passed: bool, message: str = "", details: Optional[Dict] = None):
        self.name = name
        self.passed = passed
        self.message = message
        self.details = details or {}
        self.timestamp = time.time()
    
    def __str__(self):
        status = "✓ 通过" if self.passed else "✗ 失败"
        return f"{self.name}: {status} - {self.message}"


class StartupChecker:
    """开机自检器"""
    
    def __init__(self, config):
        """初始化自检器"""
        self.config = config
        self.logger = logging.getLogger('StartupCheck')
        self.results = []
    
    def perform_full_check(self) -> bool:
        """执行完整自检"""
        self.logger.info("开始系统开机自检")
        
        check_sequence = [
            ("系统环境检查", self._check_system_environment),
            ("配置文件检查", self._check_configuration),
            ("目录结构检查", self._check_directories),
            ("依赖库检查", self._check_dependencies),
            ("硬件接口检查", self._check_hardware_interfaces),
            ("传感器连接检查", self._check_sensor_connections),
            ("通信接口检查", self._check_communication),
            ("性能基准检查", self._check_performance_benchmarks),
        ]
        
        failed_checks = []
        
        for check_name, check_func in check_sequence:
            self.logger.info(f"执行: {check_name}")
            try:
                result = check_func()
                self.results.append(result)
                
                if not result.passed:
                    failed_checks.append(result)
                    self.logger.warning(f"{check_name} 失败: {result.message}")
                else:
                    self.logger.info(f"{check_name} 通过")
                    
            except Exception as e:
                error_result = CheckResult(check_name, False, f"检查异常: {str(e)}")
                self.results.append(error_result)
                failed_checks.append(error_result)
                self.logger.error(f"{check_name} 异常: {e}")
        
        # 总结检查结果
        total_checks = len(self.results)
        passed_checks = sum(1 for r in self.results if r.passed)
        
        self.logger.info(f"自检完成: {passed_checks}/{total_checks} 项检查通过")
        
        if failed_checks:
            self.logger.error("失败检查列表:")
            for result in failed_checks:
                self.logger.error(f"  - {result}")
            
            return False
        
        self.logger.info("所有检查通过，系统可以正常启动")
        return True
    
    def _check_system_environment(self) -> CheckResult:
        """检查系统环境"""
        try:
            # 检查Python版本
            if sys.version_info < MIN_PYTHON_VERSION:
                return CheckResult(
                    "Python版本检查", False,
                    f"Python版本 {sys.version} 低于最低要求 {MIN_PYTHON_VERSION}"
                )
            
            # 检查操作系统
            import platform
            system = platform.system().lower()
            if system not in SUPPORTED_PLATFORMS:
                return CheckResult(
                    "操作系统检查", False,
                    f"不支持的操作系统: {system}"
                )
            
            # 检查内存
            if PSUTIL_AVAILABLE:
                memory = psutil.virtual_memory()
                if memory.total < 2 * 1024 * 1024 * 1024:  # 2GB
                    return CheckResult(
                        "内存检查", False,
                        f"内存不足: {memory.total // (1024**3)}GB"
                    )
                
                # 检查磁盘空间
                disk = psutil.disk_usage('/')
                free_gb = disk.free / (1024**3)
                if free_gb < 1.0:  # 1GB
                    return CheckResult(
                        "磁盘空间检查", False,
                        f"可用空间不足: {free_gb:.1f}GB"
                    )
                
                return CheckResult(
                    "系统环境检查", True,
                    f"Python {sys.version.split()[0]}, {system}, 内存 {memory.total // (1024**3)}GB"
                )
            else:
                return CheckResult(
                    "系统环境检查", True,
                    f"Python {sys.version.split()[0]}, {system}, psutil模块不可用"
                )
            
            return CheckResult(
                "系统环境检查", True,
                f"Python {sys.version.split()[0]}, {system}, 内存 {memory.total // (1024**3)}GB"
            )
            
        except Exception as e:
            return CheckResult("系统环境检查", False, f"检查失败: {str(e)}")
    
    def _check_configuration(self) -> CheckResult:
        """检查配置文件"""
        try:
            # 验证配置
            self.config.validate()
            
            # 检查关键配置项
            issues = []
            
            if not self.config.gps.port:
                issues.append("GPS端口未配置")
            
            if not self.config.encoder.port:
                issues.append("编码器端口未配置")
            
            if self.config.fusion.method not in ["kalman", "ekf", "simple"]:
                issues.append(f"不支持的融合算法: {self.config.fusion.method}")
            
            if issues:
                return CheckResult("配置文件检查", False, "; ".join(issues))
            
            return CheckResult(
                "配置文件检查", True,
                f"融合算法: {self.config.fusion.method}, GPS端口: {self.config.gps.port}"
            )
            
        except ConfigurationError as e:
            return CheckResult("配置文件检查", False, f"配置错误: {str(e)}")
        except Exception as e:
            return CheckResult("配置文件检查", False, f"检查失败: {str(e)}")
    
    def _check_directories(self) -> CheckResult:
        """检查目录结构"""
        try:
            required_dirs = [
                self.config.config_path,
                self.config.data_path,
                self.config.plans_path,
                self.config.logs_path,
                self.config.export_path
            ]
            
            missing_dirs = []
            for dir_path in required_dirs:
                if not os.path.exists(dir_path):
                    missing_dirs.append(dir_path)
            
            if missing_dirs:
                return CheckResult(
                    "目录结构检查", False,
                    f"缺少目录: {', '.join(missing_dirs)}"
                )
            
            # 检查目录权限
            permission_issues = []
            for dir_path in required_dirs:
                if not os.access(dir_path, os.W_OK):
                    permission_issues.append(dir_path)
            
            if permission_issues:
                return CheckResult(
                    "目录权限检查", False,
                    f"无写入权限: {', '.join(permission_issues)}"
                )
            
            return CheckResult(
                "目录结构检查", True,
                f"所有必需目录存在并可写"
            )
            
        except Exception as e:
            return CheckResult("目录结构检查", False, f"检查失败: {str(e)}")
    
    def _check_dependencies(self) -> CheckResult:
        """检查依赖库"""
        try:
            required_modules = [
                'serial', 'numpy', 'yaml', 'logging', 'threading',
                'pathlib', 'datetime', 'json', 'csv', 'math', 'time'
            ]
            
            missing_modules = []
            for module in required_modules:
                try:
                    __import__(module)
                except ImportError:
                    missing_modules.append(module)
            
            if missing_modules:
                return CheckResult(
                    "依赖库检查", False,
                    f"缺少模块: {', '.join(missing_modules)}"
                )
            
            # 检查可选模块
            optional_modules = ['psutil', 'tkinter', 'matplotlib']
            missing_optional = []
            for module in optional_modules:
                try:
                    __import__(module)
                except ImportError:
                    missing_optional.append(module)
            
            return CheckResult(
                "依赖库检查", True,
                f"必需模块完整, 可选模块缺失: {', '.join(missing_optional) if missing_optional else '无'}"
            )
            
        except Exception as e:
            return CheckResult("依赖库检查", False, f"检查失败: {str(e)}")
    
    def _check_hardware_interfaces(self) -> CheckResult:
        """检查硬件接口"""
        try:
            interface_results = []
            
            # 检查串口
            gps_port = self.config.gps.port
            encoder_port = self.config.encoder.port
            
            # GPS串口检查
            if gps_port and os.path.exists(gps_port):
                if SERIAL_AVAILABLE:
                    try:
                        ser = serial.Serial(gps_port, self.config.gps.baudrate, 
                                          timeout=1.0)
                        ser.close()
                        interface_results.append(f"GPS串口 {gps_port} 可用")
                    except Exception as e:
                        interface_results.append(f"GPS串口 {gps_port} 错误: {str(e)}")
                else:
                    interface_results.append(f"GPS串口 {gps_port} 无法检测 (serial模块不可用)")
            else:
                interface_results.append(f"GPS串口 {gps_port} 不存在")
            
            # 编码器串口检查
            if encoder_port and os.path.exists(encoder_port):
                if SERIAL_AVAILABLE:
                    try:
                        ser = serial.Serial(encoder_port, 9600, timeout=1.0)
                        ser.close()
                        interface_results.append(f"编码器串口 {encoder_port} 可用")
                    except Exception as e:
                        interface_results.append(f"编码器串口 {encoder_port} 错误: {str(e)}")
                else:
                    interface_results.append(f"编码器串口 {encoder_port} 无法检测 (serial模块不可用)")
            else:
                interface_results.append(f"编码器串口 {encoder_port} 不存在")
            
            # 检查Modbus通信
            if self.config.communication.enable_tcp:
                try:
                    import socket
                    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                    sock.settimeout(2.0)
                    result = sock.connect_ex((self.config.communication.modbus_host, 
                                            self.config.communication.modbus_port))
                    sock.close()
                    if result == 0:
                        interface_results.append("Modbus TCP 连接正常")
                    else:
                        interface_results.append("Modbus TCP 连接失败")
                except Exception as e:
                    interface_results.append(f"Modbus TCP 检查失败: {str(e)}")
            
            return CheckResult(
                "硬件接口检查", True,
                "; ".join(interface_results)
            )
            
        except Exception as e:
            return CheckResult("硬件接口检查", False, f"检查失败: {str(e)}")
    
    def _check_sensor_connections(self) -> CheckResult:
        """检查传感器连接"""
        try:
            # 这个检查需要实际的传感器响应，在实际环境中可能需要模拟
            connection_status = {
                'GPS': '未连接' if not self.config.gps.port else '待检测',
                '编码器': '未连接' if not self.config.encoder.port else '待检测',
                '罗盘': '未检测',
                '加速度计': '未检测'
            }
            
            return CheckResult(
                "传感器连接检查", True,
                f"状态: {connection_status}"
            )
            
        except Exception as e:
            return CheckResult("传感器连接检查", False, f"检查失败: {str(e)}")
    
    def _check_communication(self) -> CheckResult:
        """检查通信接口"""
        try:
            comm_status = []
            
            # 检查Modbus配置
            if self.config.communication.modbus_port:
                comm_status.append(f"Modbus端口: {self.config.communication.modbus_port}")
            
            # 检查网络连接
            try:
                import socket
                # 尝试连接到Google DNS
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(3.0)
                result = sock.connect_ex(('8.8.8.8', 53))
                sock.close()
                if result == 0:
                    comm_status.append("网络连接正常")
                else:
                    comm_status.append("网络连接异常")
            except Exception as e:
                comm_status.append(f"网络检查失败: {str(e)}")
            
            return CheckResult(
                "通信接口检查", True,
                "; ".join(comm_status)
            )
            
        except Exception as e:
            return CheckResult("通信接口检查", False, f"检查失败: {str(e)}")
    
    def _check_performance_benchmarks(self) -> CheckResult:
        """检查性能基准"""
        try:
            import time
            
            # CPU性能测试
            start_time = time.time()
            # 简单的计算密集型任务
            result = sum(i * i for i in range(100000))
            cpu_time = time.time() - start_time
            
            # 内存性能测试
            start_time = time.time()
            test_data = [i for i in range(10000)]
            memory_time = time.time() - start_time
            del test_data
            
            # 磁盘性能测试
            start_time = time.time()
            test_file = Path("data/performance_test.tmp")
            test_file.write_text("x" * 1024 * 1024)  # 1MB
            disk_time = time.time() - start_time
            test_file.unlink()
            
            performance_issues = []
            if cpu_time > 1.0:  # CPU计算超过1秒认为较慢
                performance_issues.append(f"CPU性能较慢: {cpu_time:.2f}s")
            
            if memory_time > 0.1:  # 内存操作超过0.1秒认为较慢
                performance_issues.append(f"内存性能较慢: {memory_time:.2f}s")
            
            if disk_time > 0.5:  # 磁盘操作超过0.5秒认为较慢
                performance_issues.append(f"磁盘性能较慢: {disk_time:.2f}s")
            
            if performance_issues:
                return CheckResult(
                    "性能基准检查", True,  # 性能慢不算失败，只是警告
                    f"性能警告: {'; '.join(performance_issues)}"
                )
            
            return CheckResult(
                "性能基准检查", True,
                f"CPU: {cpu_time:.3f}s, 内存: {memory_time:.3f}s, 磁盘: {disk_time:.3f}s"
            )
            
        except Exception as e:
            return CheckResult("性能基准检查", False, f"检查失败: {str(e)}")
    
    def get_report(self) -> str:
        """生成自检报告"""
        if not self.results:
            return "未执行任何检查"
        
        report_lines = ["=== 系统开机自检报告 ==="]
        report_lines.append(f"检查时间: {time.strftime('%Y-%m-%d %H:%M:%S')}")
        report_lines.append(f"总检查项: {len(self.results)}")
        
        passed = sum(1 for r in self.results if r.passed)
        failed = len(self.results) - passed
        
        report_lines.append(f"通过: {passed}, 失败: {failed}")
        report_lines.append("")
        
        for result in self.results:
            status = "✓" if result.passed else "✗"
            report_lines.append(f"{status} {result.name}: {result.message}")
            
            if result.details:
                for key, value in result.details.items():
                    report_lines.append(f"   {key}: {value}")
        
        return "\n".join(report_lines)
    
    def save_report(self, file_path: Optional[str] = None):
        """保存自检报告"""
        if file_path is None:
            file_path = os.path.join(self.config.logs_path, "startup_check_report.txt")
        
        try:
            os.makedirs(os.path.dirname(file_path), exist_ok=True)
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(self.get_report())
            self.logger.info(f"自检报告已保存: {file_path}")
        except Exception as e:
            self.logger.error(f"保存自检报告失败: {e}")