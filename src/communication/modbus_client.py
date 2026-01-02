"""
Modbus客户端模块
"""
import time
from typing import List, Optional, Dict, Any
from dataclasses import dataclass
from enum import Enum

from ..core.exceptions import CommunicationError, handle_exception


class ModbusFunction(Enum):
    """Modbus功能码"""
    READ_COILS = 0x01
    READ_DISCRETE_INPUTS = 0x02
    READ_HOLDING_REGISTERS = 0x03
    READ_INPUT_REGISTERS = 0x04
    WRITE_SINGLE_COIL = 0x05
    WRITE_SINGLE_REGISTER = 0x06
    WRITE_MULTIPLE_COILS = 0x0F
    WRITE_MULTIPLE_REGISTERS = 0x10


@dataclass
class ModbusConfig:
    """Modbus配置"""
    host: str = "127.0.0.1"
    port: int = 502
    timeout: float = 1.0
    retry_count: int = 3
    retry_delay: float = 0.1
    unit_id: int = 1


class ModbusClient:
    """Modbus客户端"""
    
    def __init__(self, config: ModbusConfig):
        """
        初始化Modbus客户端
        
        Args:
            config: Modbus配置
        """
        self.config = config
        self.is_connected = False
        self.connection = None
        
        # 统计信息
        self.stats = {
            "total_requests": 0,
            "successful_requests": 0,
            "failed_requests": 0,
            "last_request_time": None,
            "average_response_time": 0.0,
        }
    
    def connect(self) -> bool:
        """
        连接到Modbus服务器
        
        Returns:
            True如果连接成功，否则False
        """
        try:
            # 模拟连接（在实际应用中这里会建立真实的Modbus连接）
            self.is_connected = True
            self.stats["connection_time"] = time.time()
            
            return True
            
        except Exception as e:
            self.is_connected = False
            raise handle_exception(e, "Modbus连接")
    
    def disconnect(self) -> None:
        """断开Modbus连接"""
        self.is_connected = False
        self.connection = None
    
    def read_holding_registers(self, address: int, count: int) -> List[int]:
        """
        读取保持寄存器
        
        Args:
            address: 寄存器地址
            count: 寄存器数量
            
        Returns:
            寄存器值列表
        """
        if not self.is_connected:
            raise CommunicationError("Modbus客户端未连接")
        
        start_time = time.time()
        
        try:
            self.stats["total_requests"] += 1
            
            # 模拟读取数据
            registers = [0] * count
            for i in range(count):
                registers[i] = address + i  # 模拟返回地址值
            
            # 更新统计信息
            response_time = time.time() - start_time
            self._update_stats(True, response_time)
            
            return registers
            
        except Exception as e:
            self.stats["failed_requests"] += 1
            self.stats["total_requests"] += 1
            raise handle_exception(e, "读取保持寄存器")
    
    def write_holding_register(self, address: int, value: int) -> bool:
        """
        写入保持寄存器
        
        Args:
            address: 寄存器地址
            value: 寄存器值
            
        Returns:
            True如果写入成功
        """
        if not self.is_connected:
            raise CommunicationError("Modbus客户端未连接")
        
        start_time = time.time()
        
        try:
            self.stats["total_requests"] += 1
            
            # 模拟写入操作
            # 在实际应用中这里会发送Modbus写入请求
            
            # 更新统计信息
            response_time = time.time() - start_time
            self._update_stats(True, response_time)
            
            return True
            
        except Exception as e:
            self.stats["failed_requests"] += 1
            self.stats["total_requests"] += 1
            raise handle_exception(e, "写入保持寄存器")
    
    def read_coils(self, address: int, count: int) -> List[bool]:
        """
        读取线圈
        
        Args:
            address: 线圈地址
            count: 线圈数量
            
        Returns:
            线圈状态列表
        """
        if not self.is_connected:
            raise CommunicationError("Modbus客户端未连接")
        
        start_time = time.time()
        
        try:
            self.stats["total_requests"] += 1
            
            # 模拟读取数据
            coils = [False] * count
            for i in range(count):
                coils[i] = (address + i) % 2 == 0  # 模拟交替状态
            
            # 更新统计信息
            response_time = time.time() - start_time
            self._update_stats(True, response_time)
            
            return coils
            
        except Exception as e:
            self.stats["failed_requests"] += 1
            self.stats["total_requests"] += 1
            raise handle_exception(e, "读取线圈")
    
    def write_coil(self, address: int, value: bool) -> bool:
        """
        写入线圈
        
        Args:
            address: 线圈地址
            value: 线圈状态
            
        Returns:
            True如果写入成功
        """
        if not self.is_connected:
            raise CommunicationError("Modbus客户端未连接")
        
        start_time = time.time()
        
        try:
            self.stats["total_requests"] += 1
            
            # 模拟写入操作
            
            # 更新统计信息
            response_time = time.time() - start_time
            self._update_stats(True, response_time)
            
            return True
            
        except Exception as e:
            self.stats["failed_requests"] += 1
            self.stats["total_requests"] += 1
            raise handle_exception(e, "写入线圈")
    
    def _update_stats(self, success: bool, response_time: float):
        """更新统计信息"""
        if success:
            self.stats["successful_requests"] += 1
        else:
            self.stats["failed_requests"] += 1
        
        self.stats["last_request_time"] = time.time()
        
        # 更新平均响应时间
        total_requests = self.stats["successful_requests"] + self.stats["failed_requests"]
        if total_requests > 1:
            alpha = 0.1  # 指数移动平均
            self.stats["average_response_time"] = (
                alpha * response_time + 
                (1 - alpha) * self.stats["average_response_time"]
            )
        else:
            self.stats["average_response_time"] = response_time
    
    def is_connected_check(self) -> bool:
        """检查连接状态"""
        return self.is_connected
    
    def get_statistics(self) -> Dict[str, Any]:
        """获取统计信息"""
        return {
            **self.stats,
            "config": {
                "host": self.config.host,
                "port": self.config.port,
                "timeout": self.config.timeout,
                "unit_id": self.config.unit_id,
            },
            "connected": self.is_connected,
        }
    
    def reset_statistics(self):
        """重置统计信息"""
        self.stats = {
            "total_requests": 0,
            "successful_requests": 0,
            "failed_requests": 0,
            "last_request_time": None,
            "average_response_time": 0.0,
        }
    
    def __enter__(self):
        """上下文管理器入口"""
        self.connect()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口"""
        self.disconnect()


# 便利函数
def create_modbus_client(host: str = "127.0.0.1", port: int = 502, **kwargs) -> ModbusClient:
    """
    创建Modbus客户端实例
    
    Args:
        host: 主机地址
        port: 端口号
        **kwargs: 其他配置参数
        
    Returns:
        Modbus客户端实例
    """
    config = ModbusConfig(host=host, port=port, **kwargs)
    return ModbusClient(config)