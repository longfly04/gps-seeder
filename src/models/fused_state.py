"""
融合状态模型
"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Tuple, Optional, List
import math


@dataclass
class FusedState:
    """融合状态模型"""
    timestamp: datetime             # 时间戳
    position: Tuple[float, float]   # 本地坐标系位置(X, Y)(米)
    velocity: Tuple[float, float]   # 速度(Vx, Vy)(m/s)
    heading: float                  # 航向角(度)
    confidence: float               # 置信度(0-1)
    gnss_available: bool = True     # GNSS是否可用
    encoder_available: bool = True  # 编码器是否可用
    
    # 协方差矩阵相关(简化版本)
    position_covariance: Optional[List[List[float]]] = None  # 位置协方差 [[var_x, cov_xy], [cov_yx, var_y]]
    velocity_covariance: Optional[List[List[float]]] = None  # 速度协方差 [[var_vx, cov_vxvy], [cov_vyvx, var_vy]]
    
    # 预测相关
    prediction_time_remaining: float = 0.0  # 剩余预测时间(秒)
    last_update_time: datetime = field(default_factory=datetime.now)  # 最后更新时间
    
    def __post_init__(self):
        """初始化后处理"""
        if self.position_covariance is None:
            self.position_covariance = [[0.1, 0.0], [0.0, 0.1]]  # 默认位置协方差
        if self.velocity_covariance is None:
            self.velocity_covariance = [[0.01, 0.0], [0.0, 0.01]]  # 默认速度协方差
    
    @property
    def speed(self) -> float:
        """计算速度大小(m/s)"""
        import math
        return math.sqrt(self.velocity[0]**2 + self.velocity[1]**2)
    
    @property
    def speed_kmh(self) -> float:
        """计算速度大小(km/h)"""
        return self.speed * 3.6
    
    @property
    def position_uncertainty(self) -> float:
        """计算位置不确定性(米)"""
        if self.position_covariance is None:
            return float('inf')
        # 计算位置协方差矩阵的迹
        return (self.position_covariance[0][0] + self.position_covariance[1][1]) ** 0.5
    
    @property
    def velocity_uncertainty(self) -> float:
        """计算速度不确定性(m/s)"""
        if self.velocity_covariance is None:
            return float('inf')
        # 计算速度协方差矩阵的迹
        return (self.velocity_covariance[0][0] + self.velocity_covariance[1][1]) ** 0.5
    
    @property
    def overall_confidence(self) -> float:
        """计算总体置信度"""
        base_confidence = self.confidence
        
        # 根据传感器可用性调整置信度
        if not self.gnss_available and not self.encoder_available:
            return 0.0
        elif not self.gnss_available:
            base_confidence *= 0.7  # 只有编码器时置信度降低
        elif not self.encoder_available:
            base_confidence *= 0.9  # 只有GNSS时轻微降低
        
        # 根据预测时间调整置信度
        if self.prediction_time_remaining > 0:
            time_factor = max(0.1, 1.0 - self.prediction_time_remaining / 120.0)  # 2分钟后降到10%
            base_confidence *= time_factor
        
        return max(0.0, min(1.0, base_confidence))
    
    def get_uncertainty_ellipse(self) -> Tuple[float, float, float]:
        """获取不确定性椭圆(半长轴, 半短轴, 旋转角)"""
        if self.position_covariance is None:
            return (0.0, 0.0, 0.0)
        
        # 提取协方差矩阵元素
        var_x = self.position_covariance[0][0]
        var_y = self.position_covariance[1][1]
        cov_xy = self.position_covariance[0][1]
        
        # 计算特征值
        trace = var_x + var_y
        det = var_x * var_y - cov_xy * cov_xy
        discriminant = max(0, (trace / 2) ** 2 - det)
        
        if discriminant < 0:
            # 数值不稳定，返回默认值
            return (0.1, 0.1, 0.0)
        
        lambda1 = trace / 2 + discriminant ** 0.5
        lambda2 = trace / 2 - discriminant ** 0.5
        
        # 半轴长度(标准差的2倍，95%置信区间)
        semi_major = 2 * (lambda1 ** 0.5)
        semi_minor = 2 * (lambda2 ** 0.5)
        
        # 旋转角(主轴与X轴的夹角)
        if abs(cov_xy) > 1e-10:
            angle = math.atan2(2 * cov_xy, var_x - var_y) / 2
        else:
            angle = 0.0
        
        return (semi_major, semi_minor, math.degrees(angle))
    
    def predict(self, dt: float) -> "FusedState":
        """预测下一状态"""
        import math
        
        # 简单匀速模型预测
        new_x = self.position[0] + self.velocity[0] * dt
        new_y = self.position[1] + self.velocity[1] * dt
        
        # 增加预测不确定性
        position_noise = 0.1 * dt  # 位置噪声
        velocity_noise = 0.01 * dt  # 速度噪声
        
        # 更新协方差矩阵
        pos_cov = self.position_covariance if self.position_covariance is not None else [[0.1, 0.0], [0.0, 0.1]]
        vel_cov = self.velocity_covariance if self.velocity_covariance is not None else [[0.01, 0.0], [0.0, 0.01]]
        
        new_position_cov = [
            [pos_cov[0][0] + position_noise, pos_cov[0][1]],
            [pos_cov[1][0], pos_cov[1][1] + position_noise]
        ]
        new_velocity_cov = [
            [vel_cov[0][0] + velocity_noise, vel_cov[0][1]],
            [vel_cov[1][0], vel_cov[1][1] + velocity_noise]
        ]
        
        return FusedState(
            timestamp=self.timestamp,
            position=(new_x, new_y),
            velocity=self.velocity,
            heading=self.heading,
            confidence=self.confidence * 0.99,  # 预测时置信度略微下降
            gnss_available=self.gnss_available,
            encoder_available=self.encoder_available,
            position_covariance=new_position_cov,
            velocity_covariance=new_velocity_cov,
            prediction_time_remaining=max(0.0, self.prediction_time_remaining - dt),
            last_update_time=self.last_update_time,
        )
    
    def distance_to(self, other: "FusedState") -> float:
        """计算到另一个融合状态的欧氏距离(米)"""
        import math
        dx = self.position[0] - other.position[0]
        dy = self.position[1] - other.position[1]
        return math.sqrt(dx*dx + dy*dy)
    
    def angle_to(self, other: "FusedState") -> float:
        """计算到另一个融合状态的方位角(度)"""
        import math
        dx = other.position[0] - self.position[0]
        dy = other.position[1] - self.position[1]
        angle = math.degrees(math.atan2(dy, dx))
        return (angle + 360) % 360
    
    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "timestamp": self.timestamp.isoformat(),
            "position": self.position,
            "velocity": self.velocity,
            "heading": self.heading,
            "confidence": self.confidence,
            "gnss_available": self.gnss_available,
            "encoder_available": self.encoder_available,
            "position_covariance": self.position_covariance,
            "velocity_covariance": self.velocity_covariance,
            "prediction_time_remaining": self.prediction_time_remaining,
            "last_update_time": self.last_update_time.isoformat(),
            "speed": self.speed,
            "speed_kmh": self.speed_kmh,
            "position_uncertainty": self.position_uncertainty,
            "velocity_uncertainty": self.velocity_uncertainty,
            "overall_confidence": self.overall_confidence,
            "uncertainty_ellipse": self.get_uncertainty_ellipse(),
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> "FusedState":
        """从字典创建"""
        return cls(
            timestamp=datetime.fromisoformat(data["timestamp"]),
            position=tuple(data["position"]),
            velocity=tuple(data["velocity"]),
            heading=data["heading"],
            confidence=data["confidence"],
            gnss_available=data.get("gnss_available", True),
            encoder_available=data.get("encoder_available", True),
            position_covariance=data.get("position_covariance"),
            velocity_covariance=data.get("velocity_covariance"),
            prediction_time_remaining=data.get("prediction_time_remaining", 0.0),
            last_update_time=datetime.fromisoformat(data.get("last_update_time", datetime.now().isoformat())),
        )
    
    @classmethod
    def create_initial_state(cls, position: Tuple[float, float] = (0.0, 0.0),
                           velocity: Tuple[float, float] = (0.0, 0.0),
                           heading: float = 0.0) -> "FusedState":
        """创建初始状态"""
        return cls(
            timestamp=datetime.now(),
            position=position,
            velocity=velocity,
            heading=heading,
            confidence=1.0,  # 初始状态置信度为100%
            gnss_available=True,
            encoder_available=True,
        )