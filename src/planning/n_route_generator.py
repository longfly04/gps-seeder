"""
N型路线生成器 - 简化版本
生成用于精细播种的N型行走路线
"""
from typing import List, Tuple, Optional, Dict, Any
from dataclasses import dataclass
from enum import Enum
import math
import time


class RouteDirection(Enum):
    """路线方向"""
    NORTH_SOUTH = "north_south"  # 南北向
    EAST_WEST = "east_west"      # 东西向


class TurnDirection(Enum):
    """转弯方向"""
    LEFT = "left"    # 左转
    RIGHT = "right"  # 右转


@dataclass
class RoutePoint:
    """路线点"""
    latitude: float
    longitude: float
    altitude: float = 0.0
    heading: float = 0.0  # 航向角(度)
    row_index: int = 0    # 行索引
    point_index: int = 0  # 点索引
    is_turn_point: bool = False  # 是否为转弯点
    turn_direction: Optional[TurnDirection] = None
    timestamp: Optional[float] = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = time.time()


@dataclass
class NRouteConfig:
    """N型路线配置"""
    # 基本参数
    start_latitude: float = 0.0
    start_longitude: float = 0.0
    direction: RouteDirection = RouteDirection.NORTH_SOUTH
    
    # 地块参数
    plot_length: float = 100.0    # 地块长度(米)
    plot_width: float = 50.0      # 地块宽度(米)
    row_spacing: float = 0.6      # 行距(米)
    
    # 作业参数
    overlap: float = 0.1          # 重叠度(米)
    turn_radius: float = 5.0      # 转弯半径(米)
    start_offset: float = 2.0     # 起始偏移(米)
    end_offset: float = 2.0       # 结束偏移(米)
    
    # 精度参数
    point_spacing: float = 1.0    # 点间距(米)
    min_points_per_row: int = 10  # 每行最少点数
    
    # 方向参数
    first_turn_direction: TurnDirection = TurnDirection.RIGHT  # 第一次转弯方向
    auto_reverse_direction: bool = True  # 是否自动反向


class NRouteGenerator:
    """N型路线生成器"""
    
    def __init__(self, config: NRouteConfig):
        """
        初始化N型路线生成器
        
        Args:
            config: N型路线配置
        """
        self.config = config
        self.route_points: List[RoutePoint] = []
        self.total_distance = 0.0
        
    def generate_route(self) -> List[RoutePoint]:
        """
        生成N型路线
        
        Returns:
            路线点列表
        """
        try:
            # 清空之前的路线
            self.route_points.clear()
            
            # 计算路线参数
            params = self._calculate_route_parameters()
            
            # 生成主路线
            self._generate_main_route(params)
            
            # 添加转弯点
            self._add_turning_points(params)
            
            # 计算总距离
            self._calculate_total_distance()
            
            return self.route_points.copy()
            
        except Exception as e:
            raise Exception(f"N型路线生成失败: {e}")
    
    def _calculate_route_parameters(self) -> Dict[str, float]:
        """计算路线参数"""
        # 计算行数（转换为整数）
        num_rows = int(self.config.plot_width / self.config.row_spacing) + 1
        
        # 有效作业宽度
        effective_width = (num_rows - 1) * self.config.row_spacing
        
        # 起点和终点坐标
        start_lat = self.config.start_latitude
        start_lon = self.config.start_longitude
        
        # 计算方向向量
        if self.config.direction == RouteDirection.NORTH_SOUTH:
            # 南北向作业
            lat_step = self.config.plot_length / 111320.0  # 约1度=111.32km
            lon_step = 0.0
            heading = 0.0  # 北向
            cross_heading = 90.0  # 东向转弯
        else:
            # 东西向作业
            lat_step = 0.0
            lon_step = self.config.plot_length / (111320.0 * math.cos(math.radians(start_lat)))
            heading = 90.0  # 东向
            cross_heading = 180.0  # 南向转弯
        
        # 转弯参数
        turn_arc_length = math.pi * self.config.turn_radius
        num_turn_points = max(int(turn_arc_length / self.config.point_spacing), 5)
        
        return {
            'num_rows': num_rows,
            'effective_width': effective_width,
            'start_lat': start_lat,
            'start_lon': start_lon,
            'lat_step': lat_step,
            'lon_step': lon_step,
            'heading': heading,
            'cross_heading': cross_heading,
            'num_turn_points': num_turn_points,
            'first_turn_right': self.config.first_turn_direction == TurnDirection.RIGHT
        }
    
    def _generate_main_route(self, params: Dict[str, float]):
        """生成主路线"""
        num_rows = params['num_rows']
        start_lat = params['start_lat']
        start_lon = params['start_lon']
        lat_step = params['lat_step']
        lon_step = params['lon_step']
        heading = params['heading']
        effective_width = params['effective_width']
        
        # 生成每行的路线
        for row_idx in range(int(num_rows)):
            # 计算当前行的Y偏移
            y_offset = row_idx * self.config.row_spacing
            
            # 确定行的方向（奇数行反向）
            reverse = (row_idx % 2 == 1) and self.config.auto_reverse_direction
            
            # 起点和终点
            if self.config.direction == RouteDirection.NORTH_SOUTH:
                # 南北向作业
                row_start_lat = start_lat + y_offset * math.cos(math.radians(start_lon)) / 111320.0
                row_start_lon = start_lon
                
                if reverse:
                    # 反向作业：从南到北
                    row_end_lat = row_start_lat + lat_step
                    current_heading = 0.0  # 北向
                else:
                    # 正向作业：从北到南
                    row_end_lat = row_start_lat - lat_step
                    current_heading = 180.0  # 南向
                
                # 生成行内点
                self._generate_row_points_ns(
                    row_start_lat, row_start_lon,
                    row_end_lat, row_start_lon,  # 终点lon相同
                    current_heading, row_idx, reverse
                )
                
            else:
                # 东西向作业
                row_start_lat = start_lat
                row_start_lon = start_lon + y_offset * math.cos(math.radians(start_lat)) / 111320.0
                
                if reverse:
                    # 反向作业：从西到东
                    row_end_lon = row_start_lon + lon_step
                    current_heading = 90.0  # 东向
                else:
                    # 正向作业：从东到西
                    row_end_lon = row_start_lon - lon_step
                    current_heading = 270.0  # 西向
                
                # 生成行内点
                self._generate_row_points_ew(
                    row_start_lat, row_start_lon,
                    row_start_lat, row_end_lon,  # 终点lat相同
                    current_heading, row_idx, reverse
                )
    
    def _generate_row_points_ns(self, start_lat: float, start_lon: float,
                               end_lat: float, end_lon: float,
                               heading: float, row_idx: int, reverse: bool):
        """生成南北向行内点"""
        # 计算距离和步数
        distance = abs(end_lat - start_lat) * 111320.0
        num_points = max(int(distance / self.config.point_spacing), self.config.min_points_per_row)
        
        lat_step = (end_lat - start_lat) / num_points
        
        for i in range(num_points + 1):
            point_lat = start_lat + i * lat_step
            point_lon = start_lon
            
            # 添加起始和结束偏移
            if i == 0 and self.config.start_offset > 0:
                # 起点偏移
                offset_distance = self.config.start_offset
                if self.config.direction == RouteDirection.NORTH_SOUTH:
                    if reverse:  # 北向
                        point_lat -= offset_distance / 111320.0
                    else:  # 南向
                        point_lat += offset_distance / 111320.0
            
            if i == num_points and self.config.end_offset > 0:
                # 终点偏移
                offset_distance = self.config.end_offset
                if self.config.direction == RouteDirection.NORTH_SOUTH:
                    if reverse:  # 北向
                        point_lat += offset_distance / 111320.0
                    else:  # 南向
                        point_lat -= offset_distance / 111320.0
            
            # 创建路线点
            route_point = RoutePoint(
                latitude=point_lat,
                longitude=point_lon,
                heading=heading,
                row_index=row_idx,
                point_index=i
            )
            
            self.route_points.append(route_point)
    
    def _generate_row_points_ew(self, start_lat: float, start_lon: float,
                               end_lat: float, end_lon: float,
                               heading: float, row_idx: int, reverse: bool):
        """生成东西向行内点"""
        # 计算距离和步数
        distance = abs(end_lon - start_lon) * 111320.0 * math.cos(math.radians(start_lat))
        num_points = max(int(distance / self.config.point_spacing), self.config.min_points_per_row)
        
        lon_step = (end_lon - start_lon) / num_points
        
        for i in range(num_points + 1):
            point_lat = start_lat
            point_lon = start_lon + i * lon_step
            
            # 添加起始和结束偏移
            if i == 0 and self.config.start_offset > 0:
                # 起点偏移
                offset_distance = self.config.start_offset
                if self.config.direction == RouteDirection.EAST_WEST:
                    if reverse:  # 东向
                        point_lon += offset_distance / (111320.0 * math.cos(math.radians(start_lat)))
                    else:  # 西向
                        point_lon -= offset_distance / (111320.0 * math.cos(math.radians(start_lat)))
            
            if i == num_points and self.config.end_offset > 0:
                # 终点偏移
                offset_distance = self.config.end_offset
                if self.config.direction == RouteDirection.EAST_WEST:
                    if reverse:  # 东向
                        point_lon -= offset_distance / (111320.0 * math.cos(math.radians(start_lat)))
                    else:  # 西向
                        point_lon += offset_distance / (111320.0 * math.cos(math.radians(start_lat)))
            
            # 创建路线点
            route_point = RoutePoint(
                latitude=point_lat,
                longitude=point_lon,
                heading=heading,
                row_index=row_idx,
                point_index=i
            )
            
            self.route_points.append(route_point)
    
    def _add_turning_points(self, params: Dict[str, float]):
        """添加转弯点"""
        # 查找行之间的连接点
        row_end_indices = self._find_row_end_indices()
        
        for i in range(len(row_end_indices) - 1):
            current_row_end = row_end_indices[i]
            next_row_start = row_end_indices[i + 1]
            
            # 确定转弯方向
            turn_right = (i % 2 == 0) == params['first_turn_right']
            turn_direction = TurnDirection.RIGHT if turn_right else TurnDirection.LEFT
            
            # 生成转弯点
            self._generate_turning_arc(
                current_row_end, next_row_start, turn_direction, params
            )
    
    def _find_row_end_indices(self) -> List[int]:
        """找到每行的结束索引"""
        row_ends = []
        current_row = -1
        
        for i, point in enumerate(self.route_points):
            if point.row_index != current_row:
                # 新行开始，记录上一行的结束
                if current_row >= 0 and i > 0:
                    row_ends.append(i - 1)
                current_row = point.row_index
        
        # 添加最后一行的结束
        if self.route_points:
            row_ends.append(len(self.route_points) - 1)
        
        return row_ends
    
    def _generate_turning_arc(self, start_idx: int, end_idx: int, 
                            turn_direction: TurnDirection, params: Dict[str, float]):
        """生成转弯弧线"""
        if start_idx >= len(self.route_points) or end_idx >= len(self.route_points):
            return
        
        start_point = self.route_points[start_idx]
        end_point = self.route_points[end_idx]
        
        # 计算转弯中心
        turn_center = self._calculate_turn_center(start_point, end_point, turn_direction)
        
        # 生成转弯点
        num_points = params['num_turn_points']
        for i in range(1, int(num_points)):  # 跳过起点和终点
            t = i / num_points
            
            # 计算圆弧上的点
            turn_point = self._calculate_arc_point(
                turn_center, start_point, t, turn_direction
            )
            
            # 插入到路线中
            insert_index = start_idx + i
            self.route_points.insert(insert_index, turn_point)
            
            # 标记为转弯点
            turn_point.is_turn_point = True
            turn_point.turn_direction = turn_direction
    
    def _calculate_turn_center(self, start_point: RoutePoint, end_point: RoutePoint,
                             turn_direction: TurnDirection) -> Tuple[float, float]:
        """计算转弯中心点"""
        # 简化的转弯中心计算
        if self.config.direction == RouteDirection.NORTH_SOUTH:
            # 南北向作业，转弯为东西向
            if turn_direction == TurnDirection.RIGHT:
                # 右转：中心点在东侧
                center_lat = (start_point.latitude + end_point.latitude) / 2
                center_lon = max(start_point.longitude, end_point.longitude) + self.config.turn_radius / 111320.0
            else:
                # 左转：中心点在西侧
                center_lat = (start_point.latitude + end_point.latitude) / 2
                center_lon = min(start_point.longitude, end_point.longitude) - self.config.turn_radius / 111320.0
        else:
            # 东西向作业，转弯为南北向
            if turn_direction == TurnDirection.RIGHT:
                # 右转：中心点在南侧
                center_lat = min(start_point.latitude, end_point.latitude) - self.config.turn_radius / 111320.0
                center_lon = (start_point.longitude + end_point.longitude) / 2
            else:
                # 左转：中心点在北侧
                center_lat = max(start_point.latitude, end_point.latitude) + self.config.turn_radius / 111320.0
                center_lon = (start_point.longitude + end_point.longitude) / 2
        
        return (center_lat, center_lon)
    
    def _calculate_arc_point(self, center: Tuple[float, float], 
                           start_point: RoutePoint, t: float,
                           turn_direction: TurnDirection) -> RoutePoint:
        """计算圆弧上的点"""
        center_lat, center_lon = center
        
        # 简化的圆弧计算
        if self.config.direction == RouteDirection.NORTH_SOUTH:
            # 南北向作业
            angle_step = math.pi / 2 * t  # 90度转弯
            if turn_direction == TurnDirection.RIGHT:
                angle_step = -angle_step
            
            # 从起点到圆心的向量
            dx = (start_point.longitude - center_lon) * 111320.0 * math.cos(math.radians(center_lat))
            dy = (start_point.latitude - center_lat) * 111320.0
            
            # 旋转向量
            new_dx = dx * math.cos(angle_step) - dy * math.sin(angle_step)
            new_dy = dx * math.sin(angle_step) + dy * math.cos(angle_step)
            
            # 转回坐标
            new_lon = center_lon + new_dx / (111320.0 * math.cos(math.radians(center_lat)))
            new_lat = center_lat + new_dy / 111320.0
        else:
            # 东西向作业
            angle_step = math.pi / 2 * t  # 90度转弯
            if turn_direction == TurnDirection.RIGHT:
                angle_step = -angle_step
            
            dx = (start_point.longitude - center_lon) * 111320.0 * math.cos(math.radians(center_lat))
            dy = (start_point.latitude - center_lat) * 111320.0
            
            new_dx = dx * math.cos(angle_step) - dy * math.sin(angle_step)
            new_dy = dx * math.sin(angle_step) + dy * math.cos(angle_step)
            
            new_lon = center_lon + new_dx / (111320.0 * math.cos(math.radians(center_lat)))
            new_lat = center_lat + new_dy / 111320.0
        
        # 计算航向角
        heading = math.degrees(math.atan2(new_dy, new_dx))
        
        return RoutePoint(
            latitude=new_lat,
            longitude=new_lon,
            heading=heading,
            row_index=start_point.row_index,
            point_index=start_point.point_index,
            is_turn_point=True,
            turn_direction=turn_direction
        )
    
    def _calculate_total_distance(self):
        """计算总距离"""
        self.total_distance = 0.0
        
        for i in range(1, len(self.route_points)):
            prev_point = self.route_points[i-1]
            curr_point = self.route_points[i]
            
            # 计算两点间距离
            distance = self._calculate_gps_distance(
                prev_point.latitude, prev_point.longitude,
                curr_point.latitude, curr_point.longitude
            )
            
            self.total_distance += distance
    
    def _calculate_gps_distance(self, lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        """计算两个GPS点之间的距离"""
        # 使用简化的距离计算公式（适用于小范围）
        earth_radius = 6371000  # 地球半径(米)
        dlat = math.radians(lat2 - lat1)
        dlon = math.radians(lon2 - lon1)
        a = (math.sin(dlat/2) * math.sin(dlat/2) + 
             math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * 
             math.sin(dlon/2) * math.sin(dlon/2))
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
        return earth_radius * c
    
    def get_route_statistics(self) -> Dict[str, Any]:
        """获取路线统计信息"""
        if not self.route_points:
            return {}
        
        # 统计转弯点数量
        turn_points = [p for p in self.route_points if p.is_turn_point]
        
        # 计算覆盖面积
        bounds = self._calculate_route_bounds()
        
        return {
            "total_points": len(self.route_points),
            "total_distance": self.total_distance,
            "num_rows": max(p.row_index for p in self.route_points) + 1,
            "num_turn_points": len(turn_points),
            "estimated_area": self._calculate_covered_area(),
            "bounds": bounds,
            "direction": self.config.direction.value,
            "row_spacing": self.config.row_spacing,
            "point_spacing": self.config.point_spacing
        }
    
    def _calculate_route_bounds(self) -> Dict[str, float]:
        """计算路线边界"""
        if not self.route_points:
            return {}
        
        lats = [p.latitude for p in self.route_points]
        lons = [p.longitude for p in self.route_points]
        
        return {
            "min_latitude": min(lats),
            "max_latitude": max(lats),
            "min_longitude": min(lons),
            "max_longitude": max(lons)
        }
    
    def _calculate_covered_area(self) -> float:
        """计算覆盖面积"""
        if not self.route_points:
            return 0.0
        
        # 简化的面积计算：路径长度 × 有效作业宽度
        return self.total_distance * self.config.row_spacing
    
    def validate_route(self) -> List[str]:
        """验证路线有效性"""
        issues = []
        
        if not self.route_points:
            issues.append("路线为空")
            return issues
        
        # 检查点间距
        for i in range(1, len(self.route_points)):
            prev_point = self.route_points[i-1]
            curr_point = self.route_points[i]
            
            distance = self._calculate_gps_distance(
                prev_point.latitude, prev_point.longitude,
                curr_point.latitude, curr_point.longitude
            )
            
            if distance > self.config.point_spacing * 2:
                issues.append(f"点间距过大: {distance:.2f}m at index {i}")
        
        # 检查行数
        num_rows = max(p.row_index for p in self.route_points) + 1
        expected_rows = int(self.config.plot_width / self.config.row_spacing) + 1
        
        if num_rows != expected_rows:
            issues.append(f"行数不匹配: 实际 {num_rows}, 期望 {expected_rows}")
        
        # 检查总距离
        if self.total_distance <= 0:
            issues.append("总距离为0")
        
        return issues


# 便利函数
def create_n_route_generator(start_latitude: float, start_longitude: float,
                           plot_length: float = 100.0, plot_width: float = 50.0,
                           row_spacing: float = 0.6, direction: RouteDirection = RouteDirection.NORTH_SOUTH,
                           **kwargs) -> NRouteGenerator:
    """
    创建N型路线生成器
    
    Args:
        start_latitude: 起始纬度
        start_longitude: 起始经度
        plot_length: 地块长度
        plot_width: 地块宽度
        row_spacing: 行距
        direction: 作业方向
        **kwargs: 其他配置参数
        
    Returns:
        N型路线生成器实例
    """
    config = NRouteConfig(
        start_latitude=start_latitude,
        start_longitude=start_longitude,
        plot_length=plot_length,
        plot_width=plot_width,
        row_spacing=row_spacing,
        direction=direction,
        **kwargs
    )
    return NRouteGenerator(config)


def generate_simple_n_route(start_latitude: float, start_longitude: float,
                           length: float = 100.0, width: float = 50.0,
                           spacing: float = 0.6) -> List[RoutePoint]:
    """
    生成简单的N型路线
    
    Args:
        start_latitude: 起始纬度
        start_longitude: 起始经度
        length: 地块长度
        width: 地块宽度
        spacing: 行距
        
    Returns:
        路线点列表
    """
    generator = create_n_route_generator(
        start_latitude, start_longitude, length, width, spacing
    )
    return generator.generate_route()