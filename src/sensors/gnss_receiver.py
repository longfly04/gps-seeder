"""
GNSS接收机接口模块
"""
import time
import threading
from typing import Optional, Callable, Dict, Any
from dataclasses import dataclass

from ..models.gps_data import GPSData, GPSQuality, RTKStatus
from ..core.exceptions import GNSSError, handle_exception
from ..core.constants import *


@dataclass
class GNSSConfig:
    """GNSS配置"""
    port: str = "/dev/ttyUSB0"
    baudrate: int = GPS_DEFAULT_BAUDRATE
    timeout: float = GPS_DEFAULT_TIMEOUT
    update_frequency: float = GPS_UPDATE_FREQUENCY
    min_satellites: int = GPS_MIN_SATELLITES
    max_hdop: float = GPS_MAX_HDOP
    rtk_timeout: float = GPS_RTK_TIMEOUT
    signal_loss_threshold: float = GPS_SIGNAL_LOSS_THRESHOLD
    enable_rtk: bool = True
    rtcm_server: str = ""
    rtcm_port: int = 2101


class GNSSReceiver:
    """GNSS接收机接口"""
    
    def __init__(self, config: GNSSConfig):
        """
        初始化GNSS接收机
        
        Args:
            config: GNSS配置
        """
        self.config = config
        self.is_connected = False
        self.is_streaming = False
        self.serial_port = None
        self.data_callback: Optional[Callable[[GPSData], None]] = None
        self.stream_thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._connection_lock = threading.Lock()
        
        # 统计信息
        self.stats = {
            "total_messages": 0,
            "valid_messages": 0,
            "last_fix_time": None,
            "last_signal_time": None,
            "signal_lost_count": 0,
            "rtk_fix_count": 0,
        }
    
    def connect(self) -> bool:
        """
        连接GNSS接收机
        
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
                    raise GNSSError(f"串口 {self.config.port} 不存在", gnss_type="serial")
                
                # 打开串口
                self.serial_port = serial.Serial(
                    port=self.config.port,
                    baudrate=self.config.baudrate,
                    timeout=self.config.timeout,
                    bytesize=serial.EIGHTBITS,
                    parity=serial.PARITY_NONE,
                    stopbits=serial.STOPBITS_ONE,
                    xonxoff=False,
                    rtscts=False,
                    dsrdtr=False
                )
                
                # 配置RTK(如果启用)
                if self.config.enable_rtk:
                    self._configure_rtk()
                
                self.is_connected = True
                self.stats["connection_time"] = time.time()
                
                return True
                
            except ImportError:
                raise GNSSError("缺少pyserial库，请安装: pip install pyserial", gnss_type="dependency")
            except Exception as e:
                self.is_connected = False
                raise handle_exception(e, "GNSS连接")
    
    def disconnect(self) -> None:
        """断开GNSS接收机连接"""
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
    
    def _configure_rtk(self) -> None:
        """配置RTK参数"""
        if not self.serial_port or not self.serial_port.is_open:
            return
        
        try:
            # 发送RTK配置命令(根据具体设备调整)
            rtk_commands = [
                f"$PTNL,AVR,{self.config.rtcm_port}*XX\r\n",  # 配置RTCM端口
                "$PTNL,PJK,01*XX\r\n",  # 启用实时动态定位
            ]
            
            for cmd in rtk_commands:
                self.serial_port.write(cmd.encode('ascii'))
                time.sleep(0.1)
                
        except Exception as e:
            # RTK配置失败不影响主功能
            pass
    
    def start_streaming(self, callback: Callable[[GPSData], None]) -> None:
        """
        启动数据流
        
        Args:
            callback: GPS数据回调函数
        """
        if not self.is_connected:
            raise GNSSError("GNSS接收机未连接", gnss_type="connection")
        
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
        parser = self._get_parser()
        
        while not self._stop_event.is_set():
            try:
                if not self.serial_port or not self.serial_port.is_open:
                    time.sleep(0.1)
                    continue
                
                # 读取一行数据
                line = self.serial_port.readline()
                if not line:
                    continue
                
                # 尝试解析NMEA数据
                try:
                    line_str = line.decode('ascii', errors='ignore').strip()
                    gps_data = parser.parse_line(line_str)
                    
                    if gps_data:
                        self.stats["total_messages"] += 1
                        self.stats["valid_messages"] += 1
                        self.stats["last_signal_time"] = time.time()
                        
                        # 检查信号丢失
                        if gps_data.quality == GPSQuality.INVALID:
                            self._check_signal_loss()
                        
                        # 检查RTK固定解
                        if gps_data.rtk_status == RTKStatus.FIXED:
                            self.stats["rtk_fix_count"] += 1
                            self.stats["last_fix_time"] = time.time()
                        
                        # 调用回调函数
                        if self.data_callback:
                            self.data_callback(gps_data)
                    
                except Exception as parse_error:
                    # 解析错误不影响其他数据
                    pass
                
            except Exception as e:
                # 流循环错误
                break
        
        self.is_streaming = False
    
    def _check_signal_loss(self) -> None:
        """检查信号丢失"""
        current_time = time.time()
        
        if (self.stats.get("last_signal_time") and 
            current_time - self.stats["last_signal_time"] > self.config.signal_loss_threshold):
            self.stats["signal_lost_count"] += 1
    
    def _get_parser(self):
        """获取NMEA解析器"""
        return SimpleNMEAParser()
    
    def read_data(self) -> Optional[GPSData]:
        """
        读取一次GPS数据(非流模式)
        
        Returns:
            GPS数据或None
        """
        if not self.is_connected:
            return None
        
        try:
            if not self.serial_port or not self.serial_port.is_open:
                return None
            
            # 读取并解析一行数据
            line = self.serial_port.readline()
            if not line:
                return None
            
            line_str = line.decode('ascii', errors='ignore').strip()
            parser = self._get_parser()
            
            return parser.parse_line(line_str)
            
        except Exception as e:
            raise handle_exception(e, "GPS数据读取")
    
    def get_status(self) -> Dict[str, Any]:
        """
        获取GNSS状态信息
        
        Returns:
            状态信息字典
        """
        current_time = time.time()
        uptime = current_time - self.stats.get("connection_time", current_time)
        
        status = {
            "connected": self.is_connected,
            "streaming": self.is_streaming,
            "port": self.config.port,
            "baudrate": self.config.baudrate,
            "uptime": uptime,
            "total_messages": self.stats["total_messages"],
            "valid_messages": self.stats["valid_messages"],
            "message_rate": self.stats["valid_messages"] / max(1, uptime),
            "signal_lost_count": self.stats["signal_lost_count"],
            "rtk_fix_count": self.stats["rtk_fix_count"],
            "last_fix_time": self.stats.get("last_fix_time"),
            "last_signal_time": self.stats.get("last_signal_time"),
        }
        
        # 计算信号质量
        if self.stats["total_messages"] > 0:
            status["message_success_rate"] = self.stats["valid_messages"] / self.stats["total_messages"]
        else:
            status["message_success_rate"] = 0.0
        
        # 计算RTK固定率
        if self.stats["valid_messages"] > 0:
            status["rtk_fix_rate"] = self.stats["rtk_fix_count"] / self.stats["valid_messages"]
        else:
            status["rtk_fix_rate"] = 0.0
        
        return status
    
    def reset_stats(self) -> None:
        """重置统计信息"""
        self.stats = {
            "total_messages": 0,
            "valid_messages": 0,
            "last_fix_time": None,
            "last_signal_time": None,
            "signal_lost_count": 0,
            "rtk_fix_count": 0,
        }
    
    def __enter__(self):
        """上下文管理器入口"""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口"""
        self.disconnect()


class SimpleNMEAParser:
    """简单的NMEA解析器(备用)"""
    
    def __init__(self):
        self.last_gps_data = None
    
    def parse_line(self, line: str) -> Optional[GPSData]:
        """
        解析NMEA语句
        
        Args:
            line: NMEA语句
            
        Returns:
            GPS数据或None
        """
        if not line.startswith('$'):
            return None
        
        try:
            # 简单的GGA解析
            if line.startswith('$GPGGA') or line.startswith('$GNGGA'):
                return self._parse_gga(line)
            elif line.startswith('$GPRMC') or line.startswith('$GNRMC'):
                return self._parse_rmc(line)
            else:
                return None
                
        except Exception:
            return None
    
    def _parse_gga(self, line: str) -> Optional[GPSData]:
        """解析GGA语句"""
        try:
            parts = line.split(',')
            if len(parts) < 15:
                return None
            
            # 提取基本信息
            timestamp = parts[1]
            latitude = self._parse_coordinate(parts[2], parts[3])
            longitude = self._parse_coordinate(parts[4], parts[5])
            quality = self._parse_quality(parts[6])
            satellite_count = int(parts[7]) if parts[7] else 0
            hdop = float(parts[8]) if parts[8] else 99.0
            altitude = float(parts[9]) if parts[9] else 0.0
            
            if latitude is None or longitude is None:
                return None
            
            from datetime import datetime
            import time
            
            # 创建GPS数据
            gps_data = GPSData(
                timestamp=datetime.now(),
                latitude=latitude,
                longitude=longitude,
                altitude=altitude,
                quality=quality,
                satellite_count=satellite_count,
                hdop=hdop,
                rtk_status=RTKStatus.NOT_INITIALIZED
            )
            
            self.last_gps_data = gps_data
            return gps_data
            
        except Exception:
            return None
    
    def _parse_rmc(self, line: str) -> Optional[GPSData]:
        """解析RMC语句"""
        try:
            parts = line.split(',')
            if len(parts) < 12:
                return None
            
            # 提取速度和航向
            speed = float(parts[7]) if parts[7] else 0.0
            heading = float(parts[8]) if parts[8] else 0.0
            
            # 转换为m/s
            speed_ms = speed * 0.514444  # 节转m/s
            
            # 如果有之前的GGA数据，更新速度和航向
            if self.last_gps_data:
                self.last_gps_data.speed = speed_ms
                self.last_gps_data.heading = heading
                return self.last_gps_data
            
            return None
            
        except Exception:
            return None
    
    def _parse_coordinate(self, coord: str, direction: str) -> Optional[float]:
        """解析坐标"""
        if not coord or not direction:
            return None
        
        try:
            value = float(coord)
            degrees = int(value // 100)
            minutes = value - degrees * 100
            decimal_degrees = degrees + minutes / 60.0
            
            if direction in ['S', 'W']:
                decimal_degrees = -decimal_degrees
            
            return decimal_degrees
            
        except Exception:
            return None
    
    def _parse_quality(self, quality_str: str) -> GPSQuality:
        """解析定位质量"""
        try:
            quality_code = int(quality_str) if quality_str else 0
            return GPSQuality(quality_code)
        except Exception:
            return GPSQuality.INVALID


# 便利函数
def create_gnss_receiver(port: str = "/dev/ttyUSB0", 
                        baudrate: int = GPS_DEFAULT_BAUDRATE,
                        **kwargs) -> GNSSReceiver:
    """
    创建GNSS接收机实例
    
    Args:
        port: 串口地址
        baudrate: 波特率
        **kwargs: 其他配置参数
        
    Returns:
        GNSS接收机实例
    """
    config = GNSSConfig(port=port, baudrate=baudrate, **kwargs)
    return GNSSReceiver(config)