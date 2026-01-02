"""
编码器数据模型
"""
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional


class EncoderDirection(Enum):
    """编码器方向枚举"""
    FORWARD = 1             # 前进
    BACKWARD = -1           # 后退
    UNKNOWN = 0             # 未知


@dataclass
class EncoderData:
    """编码器数据模型"""
    timestamp: datetime             # 时间戳
    pulse_count: int                # 总脉冲计数
    delta_pulse: int                # 增量脉冲(相对上次读数)
    speed: float = 0.0              # 速度(m/s)
    direction: EncoderDirection = EncoderDirection.UNKNOWN  # 方向
    
    # 编码器参数
    pulses_per_revolution: int = 40000  # 每圈脉冲数
    wheel_diameter: float = 0.5         # 轮径(米)
    
    def __post_init__(self):
        """初始化后处理"""
        if self.direction == EncoderDirection.UNKNOWN:
            if self.delta_pulse > 0:
                self.direction = EncoderDirection.FORWARD
            elif self.delta_pulse < 0:
                self.direction = EncoderDirection.BACKWARD
    
    @property
    def wheel_circumference(self) -> float:
        """计算轮周长(米)"""
        import math
        return math.pi * self.wheel_diameter
    
    @property
    def displacement(self) -> float:
        """计算总位移(米)"""
        return (self.pulse_count / self.pulses_per_revolution) * self.wheel_circumference
    
    @property
    def delta_displacement(self) -> float:
        """计算增量位移(米)"""
        return (self.delta_pulse / self.pulses_per_revolution) * self.wheel_circumference
    
    def calculate_speed(self, prev_data: "EncoderData") -> float:
        """根据前一次数据计算速度(m/s)"""
        if prev_data is None:
            return self.speed
        
        time_diff = (self.timestamp - prev_data.timestamp).total_seconds()
        if time_diff <= 0:
            return self.speed
        
        displacement_diff = self.displacement - prev_data.displacement
        return displacement_diff / time_diff
    
    def calculate_angular_velocity(self) -> float:
        """计算角速度(rad/s)"""
        linear_velocity = self.speed
        radius = self.wheel_diameter / 2
        if radius <= 0:
            return 0.0
        return linear_velocity / radius
    
    def is_moving(self) -> bool:
        """检查是否在移动"""
        return abs(self.speed) > 0.01  # 阈值0.01 m/s
    
    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "timestamp": self.timestamp.isoformat(),
            "pulse_count": self.pulse_count,
            "delta_pulse": self.delta_pulse,
            "speed": self.speed,
            "direction": self.direction.value,
            "pulses_per_revolution": self.pulses_per_revolution,
            "wheel_diameter": self.wheel_diameter,
            "wheel_circumference": self.wheel_circumference,
            "displacement": self.displacement,
            "delta_displacement": self.delta_displacement,
            "angular_velocity": self.calculate_angular_velocity(),
            "is_moving": self.is_moving(),
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> "EncoderData":
        """从字典创建"""
        return cls(
            timestamp=datetime.fromisoformat(data["timestamp"]),
            pulse_count=data["pulse_count"],
            delta_pulse=data["delta_pulse"],
            speed=data.get("speed", 0.0),
            direction=EncoderDirection(data.get("direction", 0)),
            pulses_per_revolution=data.get("pulses_per_revolution", 40000),
            wheel_diameter=data.get("wheel_diameter", 0.5),
        )
    
    @classmethod
    def create_encoder_data(cls, pulse_count: int, delta_pulse: int = 0,
                           speed: float = 0.0, 
                           direction: EncoderDirection = EncoderDirection.UNKNOWN) -> "EncoderData":
        """创建编码器数据"""
        return cls(
            timestamp=datetime.now(),
            pulse_count=pulse_count,
            delta_pulse=delta_pulse,
            speed=speed,
            direction=direction,
        )
    
    @classmethod
    def create_with_calculation(cls, pulse_count: int, prev_pulse_count: int,
                               prev_timestamp: datetime, 
                               pulses_per_revolution: int = 40000,
                               wheel_diameter: float = 0.5) -> "EncoderData":
        """创建编码器数据并计算速度和方向"""
        now = datetime.now()
        delta_pulse = pulse_count - prev_pulse_count
        
        # 计算时间差和速度
        time_diff = (now - prev_timestamp).total_seconds()
        speed = 0.0
        direction = EncoderDirection.UNKNOWN
        
        if time_diff > 0 and delta_pulse != 0:
            circumference = math.pi * wheel_diameter
            displacement = (delta_pulse / pulses_per_revolution) * circumference
            speed = displacement / time_diff
            
            if delta_pulse > 0:
                direction = EncoderDirection.FORWARD
            elif delta_pulse < 0:
                direction = EncoderDirection.BACKWARD
        
        return cls(
            timestamp=now,
            pulse_count=pulse_count,
            delta_pulse=delta_pulse,
            speed=speed,
            direction=direction,
            pulses_per_revolution=pulses_per_revolution,
            wheel_diameter=wheel_diameter,
        )


# 添加数学导入
import math