"""
虚拟脉冲模型
"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class VirtualPulse:
    """虚拟脉冲模型"""
    timestamp: datetime             # 时间戳
    pulse_count: int                # 总脉冲计数
    delta_pulse: int                # 增量脉冲
    displacement: float             # 位移增量(米)
    
    # 脉冲生成参数
    pulses_per_revolution: int = 40000  # 每圈脉冲数
    wheel_diameter: float = 0.5         # 轮径(米)
    
    @property
    def wheel_circumference(self) -> float:
        """计算轮周长(米)"""
        import math
        return math.pi * self.wheel_diameter
    
    @property
    def total_displacement(self) -> float:
        """计算总位移(米)"""
        return (self.pulse_count / self.pulses_per_revolution) * self.wheel_circumference
    
    def calculate_pulse_density(self, previous_pulse: Optional["VirtualPulse"]) -> float:
        """计算脉冲密度(脉冲/米)"""
        if previous_pulse is None or self.displacement <= 0:
            return 0.0
        
        displacement_diff = self.displacement - previous_pulse.displacement
        if displacement_diff <= 0:
            return 0.0
        
        return self.delta_pulse / displacement_diff
    
    def validate_pulse(self, tolerance: float = 0.1) -> bool:
        """验证脉冲有效性"""
        # 检查脉冲计数是否合理
        expected_delta_pulse = (self.displacement / self.wheel_circumference) * self.pulses_per_revolution
        
        # 允许一定的容差
        relative_error = abs(self.delta_pulse - expected_delta_pulse) / max(1, expected_delta_pulse)
        return relative_error <= tolerance
    
    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "timestamp": self.timestamp.isoformat(),
            "pulse_count": self.pulse_count,
            "delta_pulse": self.delta_pulse,
            "displacement": self.displacement,
            "pulses_per_revolution": self.pulses_per_revolution,
            "wheel_diameter": self.wheel_diameter,
            "wheel_circumference": self.wheel_circumference,
            "total_displacement": self.total_displacement,
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> "VirtualPulse":
        """从字典创建"""
        return cls(
            timestamp=datetime.fromisoformat(data["timestamp"]),
            pulse_count=data["pulse_count"],
            delta_pulse=data["delta_pulse"],
            displacement=data["displacement"],
            pulses_per_revolution=data.get("pulses_per_revolution", 40000),
            wheel_diameter=data.get("wheel_diameter", 0.5),
        )
    
    @classmethod
    def create_pulse(cls, displacement: float, previous_pulse: Optional["VirtualPulse"] = None,
                    pulses_per_revolution: int = 40000, wheel_diameter: float = 0.5) -> "VirtualPulse":
        """创建虚拟脉冲"""
        wheel_circumference = math.pi * wheel_diameter
        total_pulse_count = int(displacement / wheel_circumference * pulses_per_revolution)
        
        if previous_pulse is None:
            delta_pulse = total_pulse_count
        else:
            delta_pulse = total_pulse_count - previous_pulse.pulse_count
        
        return cls(
            timestamp=datetime.now(),
            pulse_count=total_pulse_count,
            delta_pulse=delta_pulse,
            displacement=displacement,
            pulses_per_revolution=pulses_per_revolution,
            wheel_diameter=wheel_diameter,
        )


# 添加数学导入
import math