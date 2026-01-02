"""
传感器管理器模块
"""
import threading
import time
from typing import Optional, Dict, Any, List, Callable, Tuple
from dataclasses import dataclass, field

from .gnss_receiver import GNSSReceiver, GNSSConfig
from .encoder_reader import EncoderReader, EncoderConfig
from .nmea_parser import NMEAParser
from ..models.gps_data import GPSData
from ..models.encoder_data import EncoderData
from ..core.exceptions import SensorError, GNSSError, EncoderError, handle_exception
from ..core.constants import *


@dataclass
class SensorManagerConfig:
    """传感器管理器配置"""
    enable_gnss: bool = True
    enable_encoder: bool = True
    gnss_config: Optional[GNSSConfig] = None
    encoder_config: Optional[EncoderConfig] = None
    update_frequency: float = 50.0  # Hz
    connection_timeout: float = 5.0  # 秒
    retry_attempts: int = 3
    enable_auto_reconnect: bool = True


class SensorManager:
    """传感器管理器"""
    
    def __init__(self, config: SensorManagerConfig):
        """
        初始化传感器管理器
        
        Args:
            config: 传感器管理器配置
        """
        self.config = config
        self.is_initialized = False
        self.is_running = False
        
        # 传感器实例
        self.gnss_receiver: Optional[GNSSReceiver] = None
        self.encoder_reader: Optional[EncoderReader] = None
        
        # 数据回调
        self.gnss_callback: Optional[Callable[[GPSData], None]] = None
        self.encoder_callback: Optional[Callable[[EncoderData], None]] = None
        self.sensor_callback: Optional[Callable[[str, Any], None]] = None
        
        # 数据存储
        self.latest_gps_data: Optional[GPSData] = None
        self.latest_encoder_data: Optional[EncoderData] = None
        self.data_lock = threading.Lock()
        
        # 状态监控
        self.status = {
            "gnss_connected": False,
            "encoder_connected": False,
            "gnss_last_update": None,
            "encoder_last_update": None,
            "total_errors": 0,
            "connection_errors": 0,
            "data_errors": 0,
        }
        
        # 线程
        self.monitor_thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._status_lock = threading.Lock()
        
        # 统计信息
        self.stats = {
            "start_time": None,
            "gnss_data_count": 0,
            "encoder_data_count": 0,
            "successful_connections": 0,
            "failed_connections": 0,
            "last_gps_quality": "unknown",
            "last_encoder_speed": 0.0,
        }
    
    def initialize(self) -> bool:
        """
        初始化传感器管理器
        
        Returns:
            True如果初始化成功，否则False
        """
        try:
            # 创建传感器实例
            if self.config.enable_gnss:
                gnss_config = self.config.gnss_config or GNSSConfig()
                self.gnss_receiver = GNSSReceiver(gnss_config)
                self.gnss_receiver.data_callback = self._on_gnss_data
            
            if self.config.enable_encoder:
                encoder_config = self.config.encoder_config or EncoderConfig()
                self.encoder_reader = EncoderReader(encoder_config)
                self.encoder_reader.data_callback = self._on_encoder_data
            
            # 设置数据回调
            self._setup_data_callbacks()
            
            self.is_initialized = True
            self.stats["start_time"] = time.time()
            
            return True
            
        except Exception as e:
            raise handle_exception(e, "传感器管理器初始化")
    
    def _setup_data_callbacks(self) -> None:
        """设置数据回调"""
        # GNSS数据回调
        if self.gnss_receiver:
            def gnss_callback_wrapper(gps_data: GPSData):
                with self.data_lock:
                    self.latest_gps_data = gps_data
                self.stats["gnss_data_count"] += 1
                self.status["gnss_last_update"] = time.time()
                self.status["gnss_connected"] = gps_data.is_valid
                self.stats["last_gps_quality"] = gps_data.quality.name
                
                if self.gnss_callback is not None:
                    self.gnss_callback(gps_data)
                if self.sensor_callback is not None:
                    self.sensor_callback("gnss", gps_data)
            
            self.gnss_receiver.data_callback = gnss_callback_wrapper
        
        # 编码器数据回调
        if self.encoder_reader:
            def encoder_callback_wrapper(encoder_data: EncoderData):
                with self.data_lock:
                    self.latest_encoder_data = encoder_data
                self.stats["encoder_data_count"] += 1
                self.status["encoder_last_update"] = time.time()
                self.status["encoder_connected"] = encoder_data.is_moving()
                self.stats["last_encoder_speed"] = encoder_data.speed
                
                if self.encoder_callback is not None:
                    self.encoder_callback(encoder_data)
                if self.sensor_callback is not None:
                    self.sensor_callback("encoder", encoder_data)
            
            self.encoder_reader.data_callback = encoder_callback_wrapper
    
    def connect_all(self) -> Dict[str, bool]:
        """
        连接所有传感器
        
        Returns:
            连接状态字典
        """
        if not self.is_initialized:
            raise SensorError("传感器管理器未初始化", sensor_type="manager")
        
        connection_status = {}
        
        # 连接GNSS
        if self.gnss_receiver:
            try:
                success = self.gnss_receiver.connect()
                connection_status["gnss"] = success
                if success:
                    self.status["gnss_connected"] = True
                    self.stats["successful_connections"] += 1
                else:
                    self.status["gnss_connected"] = False
                    self.stats["failed_connections"] += 1
            except Exception as e:
                connection_status["gnss"] = False
                self.status["gnss_connected"] = False
                self.stats["failed_connections"] += 1
                self.status["connection_errors"] += 1
        
        # 连接编码器
        if self.encoder_reader:
            try:
                success = self.encoder_reader.connect()
                connection_status["encoder"] = success
                if success:
                    self.status["encoder_connected"] = True
                    self.stats["successful_connections"] += 1
                else:
                    self.status["encoder_connected"] = False
                    self.stats["failed_connections"] += 1
            except Exception as e:
                connection_status["encoder"] = False
                self.status["encoder_connected"] = False
                self.stats["failed_connections"] += 1
                self.status["connection_errors"] += 1
        
        return connection_status
    
    def disconnect_all(self) -> None:
        """断开所有传感器连接"""
        # 停止数据流
        self.stop_all_streams()
        
        # 断开连接
        if self.gnss_receiver:
            self.gnss_receiver.disconnect()
            self.status["gnss_connected"] = False
        
        if self.encoder_reader:
            self.encoder_reader.disconnect()
            self.status["encoder_connected"] = False
    
    def start_all_streams(self) -> None:
        """启动所有传感器数据流"""
        if self.gnss_receiver and self.gnss_receiver.is_connected and self.gnss_receiver.data_callback is not None:
            self.gnss_receiver.start_streaming(self.gnss_receiver.data_callback)
        
        if self.encoder_reader and self.encoder_reader.is_connected and self.encoder_reader.data_callback is not None:
            self.encoder_reader.start_streaming(self.encoder_reader.data_callback)
    
    def stop_all_streams(self) -> None:
        """停止所有传感器数据流"""
        if self.gnss_receiver:
            self.gnss_receiver.stop_streaming()
        
        if self.encoder_reader:
            self.encoder_reader.stop_streaming()
    
    def start_monitoring(self) -> None:
        """启动状态监控"""
        if self.monitor_thread and self.monitor_thread.is_alive():
            return
        
        self._stop_event.clear()
        self.monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.monitor_thread.start()
        self.is_running = True
    
    def stop_monitoring(self) -> None:
        """停止状态监控"""
        self._stop_event.set()
        
        if self.monitor_thread and self.monitor_thread.is_alive():
            self.monitor_thread.join(timeout=1.0)
        
        self.is_running = False
    
    def _monitor_loop(self) -> None:
        """监控循环"""
        while not self._stop_event.is_set():
            try:
                # 检查传感器状态
                self._check_sensor_status()
                
                # 自动重连
                if self.config.enable_auto_reconnect:
                    self._auto_reconnect_sensors()
                
                # 等待下一次检查
                time.sleep(1.0 / self.config.update_frequency)
                
            except Exception:
                # 忽略监控错误
                pass
    
    def _check_sensor_status(self) -> None:
        """检查传感器状态"""
        current_time = time.time()
        
        # 检查GNSS状态
        if self.gnss_receiver:
            gnss_status = self.gnss_receiver.get_status()
            if gnss_status.get("last_signal_time"):
                time_since_last = current_time - gnss_status["last_signal_time"]
                if time_since_last > self.config.connection_timeout:
                    self.status["gnss_connected"] = False
        
        # 检查编码器状态
        if self.encoder_reader:
            encoder_status = self.encoder_reader.get_status()
            if encoder_status.get("last_update_time"):
                time_since_last = current_time - encoder_status["last_update_time"]
                if time_since_last > self.config.connection_timeout:
                    self.status["encoder_connected"] = False
    
    def _auto_reconnect_sensors(self) -> None:
        """自动重连传感器"""
        current_time = time.time()
        
        # 重连GNSS
        if (self.gnss_receiver and 
            not self.status["gnss_connected"] and 
            self.config.enable_gnss):
            
            try:
                if self.gnss_receiver.connect():
                    self.status["gnss_connected"] = True
                    if self.gnss_receiver.data_callback is not None:
                        self.gnss_receiver.start_streaming(self.gnss_receiver.data_callback)
            except Exception:
                pass
        
        # 重连编码器
        if (self.encoder_reader and 
            not self.status["encoder_connected"] and 
            self.config.enable_encoder):
            
            try:
                if self.encoder_reader.connect():
                    self.status["encoder_connected"] = True
                    if self.encoder_reader.data_callback is not None:
                        self.encoder_reader.start_streaming(self.encoder_reader.data_callback)
            except Exception:
                pass
    
    def _on_gnss_data(self, gps_data: GPSData) -> None:
        """GNSS数据回调"""
        # 数据已在_setup_data_callbacks中处理
        pass
    
    def _on_encoder_data(self, encoder_data: EncoderData) -> None:
        """编码器数据回调"""
        # 数据已在_setup_data_callbacks中处理
        pass
    
    def get_latest_data(self) -> Tuple[Optional[GPSData], Optional[EncoderData]]:
        """
        获取最新数据
        
        Returns:
            (GPS数据, 编码器数据)元组
        """
        with self.data_lock:
            return self.latest_gps_data, self.latest_encoder_data
    
    def get_gps_data(self) -> Optional[GPSData]:
        """
        获取最新GPS数据
        
        Returns:
            GPS数据或None
        """
        with self.data_lock:
            return self.latest_gps_data
    
    def get_encoder_data(self) -> Optional[EncoderData]:
        """
        获取最新编码器数据
        
        Returns:
            编码器数据或None
        """
        with self.data_lock:
            return self.latest_encoder_data
    
    def get_status(self) -> Dict[str, Any]:
        """
        获取传感器管理器状态
        
        Returns:
            状态信息字典
        """
        with self._status_lock:
            status = self.status.copy()
        
        # 添加详细状态
        current_time = time.time()
        uptime = current_time - (self.stats.get("start_time") or current_time)
        
        status.update({
            "initialized": self.is_initialized,
            "running": self.is_running,
            "uptime": uptime,
            "gnss_data_count": self.stats["gnss_data_count"],
            "encoder_data_count": self.stats["encoder_data_count"],
            "successful_connections": self.stats["successful_connections"],
            "failed_connections": self.stats["failed_connections"],
            "last_gps_quality": self.stats["last_gps_quality"],
            "last_encoder_speed": self.stats["last_encoder_speed"],
        })
        
        # 添加GNSS详细状态
        if self.gnss_receiver:
            status["gnss_details"] = self.gnss_receiver.get_status()
        
        # 添加编码器详细状态
        if self.encoder_reader:
            status["encoder_details"] = self.encoder_reader.get_status()
        
        return status
    
    def set_data_callback(self, callback: Callable[[str, Any], None]) -> None:
        """
        设置数据回调函数
        
        Args:
            callback: 数据回调函数，参数为(传感器类型, 数据)
        """
        self.sensor_callback = callback
    
    def set_gnss_callback(self, callback: Callable[[GPSData], None]) -> None:
        """
        设置GPS数据回调函数
        
        Args:
            callback: GPS数据回调函数
        """
        self.gnss_callback = callback
    
    def set_encoder_callback(self, callback: Callable[[EncoderData], None]) -> None:
        """
        设置编码器数据回调函数
        
        Args:
            callback: 编码器数据回调函数
        """
        self.encoder_callback = callback
    
    def reset(self) -> None:
        """重置传感器管理器"""
        self.stop_monitoring()
        self.disconnect_all()
        
        # 重置状态
        with self.data_lock:
            self.latest_gps_data = None
            self.latest_encoder_data = None
        
        with self._status_lock:
            self.status = {
                "gnss_connected": False,
                "encoder_connected": False,
                "gnss_last_update": None,
                "encoder_last_update": None,
                "total_errors": 0,
                "connection_errors": 0,
                "data_errors": 0,
            }
        
        # 重置统计信息
        self.stats = {
            "start_time": None,
            "gnss_data_count": 0,
            "encoder_data_count": 0,
            "successful_connections": 0,
            "failed_connections": 0,
            "last_gps_quality": "unknown",
            "last_encoder_speed": 0.0,
        }
        
        # 重置传感器
        if self.gnss_receiver:
            self.gnss_receiver.reset_stats()
        
        if self.encoder_reader:
            self.encoder_reader.reset_encoder()
    
    def start(self) -> bool:
        """
        启动传感器管理器
        
        Returns:
            True如果启动成功，否则False
        """
        try:
            # 初始化
            if not self.initialize():
                return False
            
            # 连接所有传感器
            connection_status = self.connect_all()
            
            # 启动数据流
            self.start_all_streams()
            
            # 启动监控
            self.start_monitoring()
            
            return True
            
        except Exception as e:
            raise handle_exception(e, "传感器管理器启动")
    
    def stop(self) -> None:
        """停止传感器管理器"""
        self.stop_monitoring()
        self.disconnect_all()
    
    def __enter__(self):
        """上下文管理器入口"""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口"""
        self.stop()


# 便利函数
def create_sensor_manager(gnss_port: str = "/dev/ttyUSB0",
                         encoder_port: str = "/dev/ttyUSB1",
                         **kwargs) -> SensorManager:
    """
    创建传感器管理器实例
    
    Args:
        gnss_port: GNSS串口地址
        encoder_port: 编码器串口地址
        **kwargs: 其他配置参数
        
    Returns:
        传感器管理器实例
    """
    gnss_config = GNSSConfig(port=gnss_port)
    encoder_config = EncoderConfig(port=encoder_port)
    
    config = SensorManagerConfig(
        gnss_config=gnss_config,
        encoder_config=encoder_config,
        **kwargs
    )
    
    return SensorManager(config)