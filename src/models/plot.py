"""
小区数据模型
"""
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional


class PlotStatus(Enum):
    """小区状态枚举"""
    PENDING = "pending"           # 待播种
    SEEDING = "seeding"           # 播种中
    COMPLETED = "completed"       # 已完成
    SKIPPED = "skipped"           # 已跳过
    ERROR = "error"               # 错误


@dataclass
class Plot:
    """小区数据模型"""
    plot_id: int                    # 小区ID
    start_x: float                  # 起始X坐标(本地坐标系,米)
    start_y: float                  # 起始Y坐标(本地坐标系,米)
    length: float                   # 小区长度(米)
    interval: float                 # 小区间隔(米)
    density: int                    # 播种密度(粒/米)
    seed_type: str                  # 种子类型
    scheduled_time: Optional[str] = None  # 预计播种时间
    status: PlotStatus = PlotStatus.PENDING  # 小区状态
    created_at: datetime = field(default_factory=datetime.now)
    modified_at: datetime = field(default_factory=datetime.now)
    
    @property
    def end_x(self) -> float:
        """获取结束X坐标"""
        return self.start_x
    
    @property
    def end_y(self) -> float:
        """获取结束Y坐标"""
        return self.start_y + self.length
    
    @property
    def total_seeds(self) -> int:
        """获取总播种粒数"""
        return int(self.length * self.density)
    
    @property
    def seed_spacing(self) -> float:
        """获取种子间距(米)"""
        return 1.0 / self.density if self.density > 0 else 0.0
    
    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "plot_id": self.plot_id,
            "start_x": self.start_x,
            "start_y": self.start_y,
            "length": self.length,
            "interval": self.interval,
            "density": self.density,
            "seed_type": self.seed_type,
            "scheduled_time": self.scheduled_time,
            "status": self.status.value,
            "created_at": self.created_at.isoformat(),
            "modified_at": self.modified_at.isoformat(),
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> "Plot":
        """从字典创建"""
        return cls(
            plot_id=data["plot_id"],
            start_x=data["start_x"],
            start_y=data["start_y"],
            length=data["length"],
            interval=data["interval"],
            density=data["density"],
            seed_type=data["seed_type"],
            scheduled_time=data.get("scheduled_time"),
            status=PlotStatus(data.get("status", "pending")),
        )
