"""
播种规划数据模型
"""
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import List, Tuple, Optional
from .plot import Plot, PlotStatus


class RouteType(Enum):
    """路线类型枚举"""
    N_TYPE = "n_type"           # N型路线
    STRAIGHT = "straight"       # 直线路线
    ZIGZAG = "zigzag"           # 之字形路线


@dataclass
class ABLine:
    """AB线定义"""
    point_a: Tuple[float, float]    # A点坐标(经度, 纬度)
    point_b: Tuple[float, float]    # B点坐标(经度, 纬度)
    origin: Tuple[float, float] = field(default_factory=lambda: (0.0, 0.0))  # 原点坐标(本地坐标系)
    heading: float = 0.0            # 航向角(度)
    created_at: datetime = field(default_factory=datetime.now)
    
    @property
    def length(self) -> float:
        """计算AB线长度(米)"""
        import math
        lat1, lon1 = self.point_a
        lat2, lon2 = self.point_b
        
        # 简化的距离计算(适用于小范围)
        earth_radius = 6371000  # 地球半径(米)
        dlat = math.radians(lat2 - lat1)
        dlon = math.radians(lon2 - lon1)
        a = (math.sin(dlat/2) * math.sin(dlat/2) + 
             math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * 
             math.sin(dlon/2) * math.sin(dlon/2))
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
        return earth_radius * c
    
    @property
    def bearing(self) -> float:
        """计算AB线方位角(度)"""
        import math
        lat1, lon1 = self.point_a
        lat2, lon2 = self.point_b
        
        dlon = math.radians(lon2 - lon1)
        lat1_rad = math.radians(lat1)
        lat2_rad = math.radians(lat2)
        
        y = math.sin(dlon) * math.cos(lat2_rad)
        x = (math.cos(lat1_rad) * math.sin(lat2_rad) - 
             math.sin(lat1_rad) * math.cos(lat2_rad) * math.cos(dlon))
        
        bearing = math.atan2(y, x)
        return (math.degrees(bearing) + 360) % 360
    
    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "point_a": self.point_a,
            "point_b": self.point_b,
            "origin": self.origin,
            "heading": self.heading,
            "length": self.length,
            "bearing": self.bearing,
            "created_at": self.created_at.isoformat(),
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> "ABLine":
        """从字典创建"""
        return cls(
            point_a=tuple(data["point_a"]),
            point_b=tuple(data["point_b"]),
            origin=tuple(data.get("origin", (0.0, 0.0))),
            heading=data.get("heading", 0.0),
        )


@dataclass
class SeedPlan:
    """播种规划数据模型"""
    plan_id: str                    # 规划ID
    plots: List[Plot] = field(default_factory=list)  # 小区列表
    ab_line: Optional[ABLine] = None  # AB线定义
    route_type: RouteType = RouteType.N_TYPE  # 路线类型
    name: str = ""                  # 规划名称
    description: str = ""           # 规划描述
    created_at: datetime = field(default_factory=datetime.now)
    modified_at: datetime = field(default_factory=datetime.now)
    
    def add_plot(self, plot: Plot) -> None:
        """添加小区"""
        self.plots.append(plot)
        self.modified_at = datetime.now()
    
    def remove_plot(self, plot_id: int) -> bool:
        """移除小区"""
        for i, plot in enumerate(self.plots):
            if plot.plot_id == plot_id:
                del self.plots[i]
                self.modified_at = datetime.now()
                return True
        return False
    
    def get_plot(self, plot_id: int) -> Optional[Plot]:
        """获取指定ID的小区"""
        for plot in self.plots:
            if plot.plot_id == plot_id:
                return plot
        return None
    
    def get_plots_by_seed_type(self, seed_type: str) -> List[Plot]:
        """根据种子类型获取小区"""
        return [plot for plot in self.plots if plot.seed_type == seed_type]
    
    def get_plots_by_status(self, status) -> List[Plot]:
        """根据状态获取小区"""
        return [plot for plot in self.plots if plot.status == status]
    
    @property
    def total_plots(self) -> int:
        """获取总小区数"""
        return len(self.plots)
    
    @property
    def total_area(self) -> float:
        """获取总面积(平方米)"""
        return sum(plot.length for plot in self.plots)
    
    @property
    def total_seeds(self) -> int:
        """获取总播种粒数"""
        return sum(plot.total_seeds for plot in self.plots)
    
    @property
    def seed_types(self) -> List[str]:
        """获取种子类型列表"""
        return list(set(plot.seed_type for plot in self.plots))
    
    def calculate_progress(self) -> float:
        """计算完成进度(0-1)"""
        if not self.plots:
            return 0.0
        
        completed_plots = len(self.get_plots_by_status(PlotStatus.COMPLETED))
        return completed_plots / len(self.plots)
    
    def sort_plots_by_sequence(self) -> None:
        """按顺序排序小区"""
        self.plots.sort(key=lambda p: p.plot_id)
        self.modified_at = datetime.now()
    
    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "plan_id": self.plan_id,
            "name": self.name,
            "description": self.description,
            "route_type": self.route_type.value,
            "ab_line": self.ab_line.to_dict() if self.ab_line else None,
            "plots": [plot.to_dict() for plot in self.plots],
            "total_plots": self.total_plots,
            "total_area": self.total_area,
            "total_seeds": self.total_seeds,
            "seed_types": self.seed_types,
            "progress": self.calculate_progress(),
            "created_at": self.created_at.isoformat(),
            "modified_at": self.modified_at.isoformat(),
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> "SeedPlan":
        """从字典创建"""
        plan = cls(
            plan_id=data["plan_id"],
            name=data.get("name", ""),
            description=data.get("description", ""),
            route_type=RouteType(data.get("route_type", "n_type")),
        )
        
        if data.get("ab_line"):
            plan.ab_line = ABLine.from_dict(data["ab_line"])
        
        if data.get("plots"):
            plan.plots = [Plot.from_dict(plot_data) for plot_data in data["plots"]]
        
        return plan