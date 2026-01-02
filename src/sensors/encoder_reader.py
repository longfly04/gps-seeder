"""
编码器读取模块
"""
import time
import threading
from datetime import datetime
from typing import Optional, Callable, Dict, Any
from dataclasses import dataclass

from ..models.encoder_data import EncoderData, EncoderDirection
from ..core.exceptions import EncoderError, handle_exception
from ..core.constants import *


@dataclass
class EncoderConfig:
    """编码器配置"""
    port: str = "/dev/ttyUSB1"
    pulses_per_revolution: int = ENCODER_DEFAULT_PULSES_PER_REVOLUTION
    wheel_diameter: float = ENCODER_DEFAULT_WHEEL_DIAMETER
    min_update_frequency: float = ENCODER_MIN_UPDATE_FREQUENCY
    direction_threshold: float = ENCODER_DIRECTION_THRESHOLD
    enable_direction_detection: bool = True


class EncoderReader:
    """编码器读取器"""
    
    def __init__(self, config: EncoderConfig):
        """
        初始化编码器读取器
        
        Args:
            config: 编码器配置
        """
        self.config = config
        self.is_connected = False
        self.is_streaming = False
        self.serial_port = None
        self.data_callback: Optional[Callable[[EncoderData], None]] = None
        self.stream_thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._connection_lock = threading.Lock()
        
        # 状态变量
        self.last_pulse_count = 0
        self.last_timestamp = None
        self.last_encoder_data: Optional[EncoderData] = None
        
        # 统计信息
        self.stats = {
            "total_readings": 0,
            "valid_readings": 0,
            "last_update_time": None,
            "connection_time": None,
            "max_frequency": 0.0,
            "min_frequency": float('inf'),
        }
    
    def connect(self) -> bool:
        """
        连接编码器
        
        Returns:
            True如果连接成功，否则False
        """
        with self._connection_lock:
            try:
                import serial
                import serial.tools.list_ports
                
                # 检查端口是否存在
                available_ports = [port.device for port in serial.tools.list_ports.comports()]
                if self.config.port not in available_ports:
                    raise EncoderError(f"串口 {self.config.port} 不存在", encoder_id="serial")
                
                # 打开串口
                self.serial_port = serial.Serial(
                    port=self.config.port,
                    baudrate=19200,  # 编码器通常使用较低波特率
                    timeout=0.1,  # 编码器需要快速响应
                    bytesize=serial.EIGHTBITS,
                    parity=serial.PARITY_NONE,
                    stopbits=serial.STOPBITS_ONE,
                    xonxoff=False,
                    rtscts=False,
                    dsrdtr=False
                )
                
                self.is_connected = True
                self.stats["connection_time"] = time.time()
                
                # 初始化编码器状态
                self._initialize_encoder()
                
                return True
                
            except ImportError:
                raise EncoderError("缺少pyserial库，请安装: pip install pyserial", encoder_id="dependency")
            except Exception as e:
                self.is_connected = False
                raise handle_exception(e, "编码器连接")
    
    def disconnect(self) -> None:
        """断开编码器连接"""
        self.stop_streaming()
        
        with self._connection_lock:
            if self.serial_port and self.serial_port.is_open:
                try:
                    self.serial_port.close()
                except Exception as e:
                    # 忽略关闭错误
                    pass
            
            self.serial_port = None
            self.is_connected = False
    
    def _initialize_encoder(self) -> None:
        """初始化编码器状态"""
        try:
            # 读取初始脉冲计数
            initial_count = self._read_pulse_count()
            if initial_count is not None:
                self.last_pulse_count = initial_count
                self.last_timestamp = time.time()
                
                # 创建初始编码器数据
                self.last_encoder_data = EncoderData.create_encoder_data(
                    pulse_count=initial_count,
                    delta_pulse=0,
                    speed=0.0,
                    direction=EncoderDirection.UNKNOWN
                )
                
        except Exception as e:
            # 初始化失败不影响主功能
            pass
    
    def _read_pulse_count(self) -> Optional[int]:
        """
        读取脉冲计数
        
        Returns:
            脉冲计数或None
        """
        if not self.serial_port or not self.serial_port.is_open:
            return None
        
        try:
            # 尝试读取脉冲计数
            # 具体格式取决于编码器设备
            line = self.serial_port.readline()
            if not line:
                return None
            
            # 解析脉冲计数(简化示例)
            line_str = line.decode('ascii', errors='ignore').strip()
            
            # 尝试提取数字
            import re
            numbers = re.findall(r'\d+', line_str)
            if numbers:
                return int(numbers[0])
            
            return None
            
        except Exception:
            return None
    
    def start_streaming(self, callback: Callable[[EncoderData], None]) -> None:
        """
        启动数据流
        
        Args:
            callback: 编码器数据回调函数
        """
        if not self.is_connected:
            raise EncoderError("编码器未连接", encoder_id="connection")
        
        if self.is_streaming:
            return
        
        self.data_callback = callback
        self._stop_event.clear()
        
        self.stream_thread = threading.Thread(target=self._streaming_loop, daemon=True)
        self.stream_thread.start()
        self.is_streaming = True
    
    def stop_streaming(self) -> None:
        """停止数据流"""
        if not self.is_streaming:
            return
        
        self._stop_event.set()
        
        if self.stream_thread and self.stream_thread.is_alive():
            self.stream_thread.join(timeout=1.0)
        
        self.is_streaming = False
        self.data_callback = None
    
    def _streaming_loop(self) -> None:
        """数据流循环"""
        while not self._stop_event.is_set():
            try:
                current_time = time.time()
                
                # 读取脉冲计数
                current_pulse_count = self._read_pulse_count()
                
                if current_pulse_count is not None:
                    self.stats["total_readings"] += 1
                    
                    # 计算增量
                    delta_pulse = current_pulse_count - self.last_pulse_count
                    
                    # 计算速度和方向
                    speed, direction = self._calculate_speed_and_direction(
                        delta_pulse, self.last_timestamp, current_time
                    )
                    
                    # 创建编码器数据
                    encoder_data = EncoderData(
                        timestamp=datetime.now(),
                        pulse_count=current_pulse_count,
                        delta_pulse=delta_pulse,
                        speed=speed,
                        direction=direction,
                        pulses_per_revolution=self.config.pulses_per_revolution,
                        wheel_diameter=self.config.wheel_diameter
                    )
                    
                    self.last_encoder_data = encoder_data
                    self.last_pulse_count = current_pulse_count
                    self.last_timestamp = current_time
                    
                    # 更新统计信息
                    self.stats["valid_readings"] += 1
                    self.stats["last_update_time"] = current_time
                    
                    # 计算频率
                    if self.last_timestamp:
                        frequency = 1.0 / (current_time - self.last_timestamp)
                        self.stats["max_frequency"] = max(self.stats["max_frequency"], frequency)
                        self.stats["min_frequency"] = min(self.stats["min_frequency"], frequency)
                    
                    # 调用回调函数
                    if self.data_callback:
                        self.data_callback(encoder_data)
                
                # 控制读取频率
                time.sleep(1.0 / self.config.min_update_frequency)
                
            except Exception as e:
                # 流循环错误
                break
        
        self.is_streaming = False
    
    def _calculate_speed_and_direction(self, delta_pulse: int, 
                                     last_timestamp: Optional[float], 
                                     current_time: float) -> tuple:
        """
        计算速度和方向
        
        Args:
            delta_pulse: 增量脉冲
            last_timestamp: 上次时间戳
            current_time: 当前时间
            
        Returns:
            (速度, 方向)元组
        """
        speed = 0.0
        direction = EncoderDirection.UNKNOWN
        
        if last_timestamp is None:
            return speed, direction
        
        # 计算时间差
        time_diff = current_time - last_timestamp
        if time_diff <= 0:
            return speed, direction
        
        # 计算位移
        displacement = (delta_pulse / self.config.pulses_per_revolution) * (math.pi * self.config.wheel_diameter)
        
        # 计算速度(m/s)
        speed = displacement / time_diff
        
        # 确定方向
        if abs(speed) < self.config.direction_threshold:
            direction = EncoderDirection.UNKNOWN
        elif speed > 0:
            direction = EncoderDirection.FORWARD
        else:
            direction = EncoderDirection.BACKWARD
            speed = abs(speed)  # 速度取绝对值
        
        return speed, direction
    
    def read_pulse(self) -> Optional[int]:
        """
        读取一次脉冲计数(非流模式)
        
        Returns:
            脉冲计数或None
        """
        return self._read_pulse_count()
    
    def calculate_speed(self, delta_pulse: int, delta_time: float) -> float:
        """
        计算速度
        
        Args:
            delta_pulse: 增量脉冲
            delta_time: 时间间隔(秒)
            
        Returns:
            速度(m/s)
        """
        if delta_time <= 0:
            return 0.0
        
        displacement = (delta_pulse / self.config.pulses_per_revolution) * (math.pi * self.config.wheel_diameter)
        return displacement / delta_time
    
    def calculate_displacement(self, pulse_count: int) -> float:
        """
        计算位移
        
        Args:
            pulse_count: 脉冲计数
            
        Returns:
            位移(米)
        """
        return (pulse_count / self.config.pulses_per_revolution) * (math.pi * self.config.wheel_diameter)
    
    def reset_encoder(self) -> None:
        """重置编码器状态"""
        self.last_pulse_count = 0
        self.last_timestamp = None
        self.last_encoder_data = None
        self.stats["total_readings"] = 0
        self.stats["valid_readings"] = 0
        self.stats["last_update_time"] = None
        self.stats["max_frequency"] = 0.0
        self.stats["min_frequency"] = float('inf')
    
    def get_status(self) -> Dict[str, Any]:
        """
        获取编码器状态信息
        
        Returns:
            状态信息字典
        """
        current_time = time.time()
        
        status = {
            "connected": self.is_connected,
            "streaming": self.is_streaming,
            "port": self.config.port,
            "pulses_per_revolution": self.config.pulses_per_revolution,
            "wheel_diameter": self.config.wheel_diameter,
            "uptime": current_time - self.stats.get("connection_time", current_time),
            "total_readings": self.stats["total_readings"],
            "valid_readings": self.stats["valid_readings"],
            "last_update_time": self.stats.get("last_update_time"),
            "max_frequency": self.stats["max_frequency"] if self.stats["max_frequency"] > 0 else 0.0,
            "min_frequency": self.stats["min_frequency"] if self.stats["min_frequency"] != float('inf') else 0.0,
        }
        
        # 计算读取成功率
        if self.stats["total_readings"] > 0:
            status["reading_success_rate"] = self.stats["valid_readings"] / self.stats["total_readings"]
        else:
            status["reading_success_rate"] = 0.0
        
        # 计算当前速度
        if self.last_encoder_data:
            status["current_speed"] = self.last_encoder_data.speed
            status["current_direction"] = self.last_encoder_data.direction.value
            status["current_pulse_count"] = self.last_encoder_data.pulse_count
            status["displacement"] = self.last_encoder_data.displacement
        else:
            status["current_speed"] = 0.0
            status["current_direction"] = "unknown"
            status["current_pulse_count"] = 0
            status["displacement"] = 0.0
        
        return status
    
    def get_latest_data(self) -> Optional[EncoderData]:
        """
        获取最新的编码器数据
        
        Returns:
            最新的编码器数据或None
        """
        return self.last_encoder_data
    
    def __enter__(self):
        """上下文管理器入口"""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口"""
        self.disconnect()


class SimulatedEncoderReader(EncoderReader):
    """模拟编码器读取器(用于测试)"""
    
    def __init__(self, config: EncoderConfig):
        super().__init__(config)
        self.simulation_speed = 1.0  # m/s
        self.direction = EncoderDirection.FORWARD
        self._simulation_thread: Optional[threading.Thread] = None
    
    def connect(self) -> bool:
        """连接模拟编码器"""
        self.is_connected = True
        self.stats["connection_time"] = time.time()
        self._initialize_encoder()
        return True
    
    def _read_pulse_count(self) -> Optional[int]:
        """模拟读取脉冲计数"""
        if not self.is_connected:
            return None
        
        # 模拟脉冲生成
        current_time = time.time()
        if self.last_timestamp is None:
            self.last_timestamp = current_time
        
        time_diff = current_time - self.last_timestamp
        
        # 根据速度和方向计算脉冲
        displacement = self.simulation_speed * time_diff
        wheel_circumference = math.pi * self.config.wheel_diameter
        pulses = (displacement / wheel_circumference) * self.config.pulses_per_revolution
        
        # 模拟脉冲计数增加
        simulated_pulse_count = int(pulses) + self.last_pulse_count
        
        return simulated_pulse_count
    
    def set_simulation_speed(self, speed: float) -> None:
        """
        设置模拟速度
        
        Args:
            speed: 速度(m/s)
        """
        self.simulation_speed = max(0.0, speed)
    
    def set_simulation_direction(self, direction: EncoderDirection) -> None:
        """
        设置模拟方向
        
        Args:
            direction: 移动方向
        """
        self.direction = direction


# 便利函数
def create_encoder_reader(port: str = "/dev/ttyUSB1", 
                         pulses_per_revolution: int = ENCODER_DEFAULT_PULSES_PER_REVOLUTION,
                         wheel_diameter: float = ENCODER_DEFAULT_WHEEL_DIAMETER,
                         **kwargs) -> EncoderReader:
    """
    创建编码器读取器实例
    
    Args:
        port: 串口地址
        pulses_per_revolution: 每圈脉冲数
        wheel_diameter: 轮径(米)
        **kwargs: 其他配置参数
        
    Returns:
        编码器读取器实例
    """
    config = EncoderConfig(
        port=port,
        pulses_per_revolution=pulses_per_revolution,
        wheel_diameter=wheel_diameter,
        **kwargs
    )
    return EncoderReader(config)


def create_simulated_encoder_reader(**kwargs) -> SimulatedEncoderReader:
    """
    创建模拟编码器读取器实例
    
    Args:
        **kwargs: 配置参数
        
    Returns:
        模拟编码器读取器实例
    """
    config = EncoderConfig(**kwargs)
    return SimulatedEncoderReader(config)


# 添加数学导入
import math