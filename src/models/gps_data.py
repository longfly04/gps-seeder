"""
GPS数据模型
"""
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional


class GPSQuality(Enum):
    """GPS定位质量枚举"""
    INVALID = 0           # 无效定位
    GPS_SPS = 1           # GPS SPS定位
    DGPS_SPS = 2          # 差分GPS SPS定位
    GPS_PPS = 3           # GPS PPS定位
    REAL_TIME_KINEMATIC = 4  # RTK实时动态定位
    FLOAT_RTK = 5         # 浮点RTK定位
    ESTIMATED = 6         # 估算定位
    MANUAL = 7            # 手动输入定位
    SIMULATION = 8        # 仿真定位


class RTKStatus(Enum):
    """RTK状态枚举"""
    NOT_INITIALIZED = 0   # 未初始化
    INITIALIZING = 1      # 初始化中
    FLOATING = 2          # 浮点解
    FIXED = 3             # 固定解
    BAD_GEOMETRY = 4      # 几何图形差
    INSUFFICIENT_OBS = 5  # 观测数据不足


@dataclass
class GPSData:
    """GPS数据模型"""
    timestamp: datetime             # 时间戳
    latitude: float                 # 纬度(度)
    longitude: float                # 经度(度)
    altitude: float = 0.0           # 高度(米)
    speed: float = 0.0              # 速度(m/s)
    heading: float = 0.0            # 航向角(度)
    quality: GPSQuality = GPSQuality.INVALID  # 定位质量
    satellite_count: int = 0        # 卫星数量
    rtk_status: RTKStatus = RTKStatus.NOT_INITIALIZED  # RTK状态
    hdop: float = 99.0              # 水平精度因子
    vdop: float = 99.0              # 垂直精度因子
    pdop: float = 99.0              # 位置精度因子
    
    @property
    def is_valid(self) -> bool:
        """检查数据是否有效"""
        return self.quality != GPSQuality.INVALID
    
    @property
    def is_rtk_fixed(self) -> bool:
        """检查是否为RTK固定解"""
        return self.rtk_status == RTKStatus.FIXED
    
    @property
    def has_rtk_solution(self) -> bool:
        """检查是否有RTK解"""
        return self.rtk_status in [RTKStatus.FLOATING, RTKStatus.FIXED]
    
    @property
    def accuracy_horizontal(self) -> float:
        """计算水平精度(米)"""
        if self.hdop >= 99.0:
            return float('inf')
        return self.hdop * 5.0  # 假设基础精度为5米
    
    @property
    def accuracy_vertical(self) -> float:
        """计算垂直精度(米)"""
        if self.vdop >= 99.0:
            return float('inf')
        return self.vdop * 10.0  # 假设基础精度为10米
    
    def distance_to(self, other: "GPSData") -> float:
        """计算到另一个GPS点的距离(米)"""
        import math
        
        # 简化的距离计算(适用于小范围)
        earth_radius = 6371000  # 地球半径(米)
        dlat = math.radians(other.latitude - self.latitude)
        dlon = math.radians(other.longitude - self.longitude)
        a = (math.sin(dlat/2) * math.sin(dlat/2) + 
             math.cos(math.radians(self.latitude)) * math.cos(math.radians(other.latitude)) * 
             math.sin(dlon/2) * math.sin(dlon/2))
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
        return earth_radius * c
    
    def bearing_to(self, other: "GPSData") -> float:
        """计算到另一个GPS点的方位角(度)"""
        import math
        
        dlon = math.radians(other.longitude - self.longitude)
        lat1_rad = math.radians(self.latitude)
        lat2_rad = math.radians(other.latitude)
        
        y = math.sin(dlon) * math.cos(lat2_rad)
        x = (math.cos(lat1_rad) * math.sin(lat2_rad) - 
             math.sin(lat1_rad) * math.cos(lat2_rad) * math.cos(dlon))
        
        bearing = math.atan2(y, x)
        return (math.degrees(bearing) + 360) % 360
    
    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "timestamp": self.timestamp.isoformat(),
            "latitude": self.latitude,
            "longitude": self.longitude,
            "altitude": self.altitude,
            "speed": self.speed,
            "heading": self.heading,
            "quality": self.quality.value,
            "satellite_count": self.satellite_count,
            "rtk_status": self.rtk_status.value,
            "hdop": self.hdop,
            "vdop": self.vdop,
            "pdop": self.pdop,
            "is_valid": self.is_valid,
            "is_rtk_fixed": self.is_rtk_fixed,
            "has_rtk_solution": self.has_rtk_solution,
            "accuracy_horizontal": self.accuracy_horizontal,
            "accuracy_vertical": self.accuracy_vertical,
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> "GPSData":
        """从字典创建"""
        return cls(
            timestamp=datetime.fromisoformat(data["timestamp"]),
            latitude=data["latitude"],
            longitude=data["longitude"],
            altitude=data.get("altitude", 0.0),
            speed=data.get("speed", 0.0),
            heading=data.get("heading", 0.0),
            quality=GPSQuality(data.get("quality", 0)),
            satellite_count=data.get("satellite_count", 0),
            rtk_status=RTKStatus(data.get("rtk_status", 0)),
            hdop=data.get("hdop", 99.0),
            vdop=data.get("vdop", 99.0),
            pdop=data.get("pdop", 99.0),
        )
    
    @classmethod
    def create_valid_gps(cls, latitude: float, longitude: float, 
                        altitude: float = 0.0, speed: float = 0.0,
                        heading: float = 0.0, quality: GPSQuality = GPSQuality.GPS_SPS,
                        satellite_count: int = 4, rtk_status: RTKStatus = RTKStatus.NOT_INITIALIZED) -> "GPSData":
        """创建有效的GPS数据"""
        return cls(
            timestamp=datetime.now(),
            latitude=latitude,
            longitude=longitude,
            altitude=altitude,
            speed=speed,
            heading=heading,
            quality=quality,
            satellite_count=satellite_count,
            rtk_status=rtk_status,
        )