"""
CSV导入模块
从CSV文件导入播种规划数据
"""
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass
from enum import Enum
import csv
import os
import logging
from pathlib import Path

from ..models.plot import Plot, PlotStatus
from ..models.seed_plan import SeedPlan, ABLine, RouteType
from .n_route_generator import NRouteGenerator, NRouteConfig, RouteDirection
from ..core.exceptions import PlanningError, handle_exception


class ImportMode(Enum):
    """导入模式"""
    PLOTS_ONLY = "plots_only"           # 仅导入小区
    PLANS_ONLY = "plans_only"           # 仅导入规划
    FULL_IMPORT = "full_import"         # 完整导入
    ROUTES_ONLY = "routes_only"         # 仅导入路线


class CSVFormat(Enum):
    """CSV格式类型"""
    STANDARD_PLOTS = "standard_plots"      # 标准小区格式
    GPS_COORDINATES = "gps_coordinates"    # GPS坐标格式
    ROUTE_POINTS = "route_points"          # 路线点格式
    SEEDING_PLAN = "seeding_plan"          # 播种计划格式
    CUSTOM = "custom"                      # 自定义格式


@dataclass
class ImportConfig:
    """导入配置"""
    file_path: str                    # CSV文件路径
    format_type: CSVFormat = CSVFormat.STANDARD_PLOTS
    import_mode: ImportMode = ImportMode.FULL_IMPORT
    
    # 数据映射
    column_mapping: Optional[Dict[str, str]] = None  # 列映射
    
    # 验证选项
    validate_data: bool = True
    skip_invalid_rows: bool = True
    
    # 坐标系设置
    coordinate_system: str = "wgs84"
    coordinate_origin: Optional[Tuple[float, float]] = None  # (latitude, longitude)
    
    # 默认值
    default_seed_type: str = "corn"
    default_density: int = 60000
    default_row_spacing: float = 0.6
    
    # 输出选项
    create_backup: bool = True
    log_level: str = "INFO"
    
    def __post_init__(self):
        if self.column_mapping is None:
            self._setup_default_mapping()
    
    def _setup_default_mapping(self):
        """设置默认列映射"""
        if self.format_type == CSVFormat.STANDARD_PLOTS:
            self.column_mapping = {
                "plot_id": "plot_id",
                "start_x": "start_x",
                "start_y": "start_y", 
                "length": "length",
                "interval": "interval",
                "density": "density",
                "seed_type": "seed_type"
            }
        elif self.format_type == CSVFormat.GPS_COORDINATES:
            self.column_mapping = {
                "plot_id": "plot_id",
                "latitude": "latitude",
                "longitude": "longitude",
                "length": "length",
                "width": "width",
                "density": "density",
                "seed_type": "seed_type"
            }
        elif self.format_type == CSVFormat.ROUTE_POINTS:
            self.column_mapping = {
                "sequence": "sequence",
                "latitude": "latitude",
                "longitude": "longitude",
                "heading": "heading",
                "row_index": "row_index"
            }
        elif self.format_type == CSVFormat.SEEDING_PLAN:
            self.column_mapping = {
                "plan_id": "plan_id",
                "plot_id": "plot_id",
                "crop_type": "crop_type",
                "area": "area",
                "density": "density",
                "seed_spacing": "seed_spacing"
            }


class CSVImporter:
    """CSV导入器"""
    
    def __init__(self, config: ImportConfig, logger: Optional[logging.Logger] = None):
        """
        初始化CSV导入器
        
        Args:
            config: 导入配置
            logger: 日志记录器
        """
        self.config = config
        self.logger = logger or logging.getLogger(__name__)
        self.stats = {
            "total_rows": 0,
            "valid_rows": 0,
            "invalid_rows": 0,
            "imported_plots": 0,
            "imported_plans": 0,
            "errors": []
        }
    
    def import_data(self) -> Dict[str, Any]:
        """
        导入CSV数据
        
        Returns:
            导入结果字典
        """
        try:
            self.logger.info(f"开始导入CSV文件: {self.config.file_path}")
            
            # 检查文件是否存在
            if not os.path.exists(self.config.file_path):
                raise PlanningError(f"CSV文件不存在: {self.config.file_path}")
            
            # 读取CSV文件
            csv_data = self._read_csv_file()
            
            # 解析数据
            parsed_data = self._parse_csv_data(csv_data)
            
            # 验证数据
            if self.config.validate_data:
                parsed_data = self._validate_data(parsed_data)
            
            # 转换数据
            result_data = self._transform_data(parsed_data)
            
            # 生成统计信息
            self._update_stats()
            
            self.logger.info(f"CSV导入完成: 成功{self.stats['valid_rows']}行, 失败{self.stats['invalid_rows']}行")
            
            return {
                "success": True,
                "data": result_data,
                "stats": self.stats,
                "file_path": self.config.file_path
            }
            
        except Exception as e:
            self.logger.error(f"CSV导入失败: {e}")
            self.stats["errors"].append(str(e))
            return {
                "success": False,
                "error": str(e),
                "stats": self.stats
            }
    
    def _read_csv_file(self) -> List[Dict[str, str]]:
        """读取CSV文件"""
        data = []
        
        try:
            with open(self.config.file_path, 'r', encoding='utf-8-sig') as file:
                # 检测分隔符
                sample = file.read(1024)
                file.seek(0)
                
                if ',' in sample:
                    delimiter = ','
                elif ';' in sample:
                    delimiter = ';'
                elif '\t' in sample:
                    delimiter = '\t'
                else:
                    delimiter = ','
                
                # 读取CSV数据
                reader = csv.DictReader(file, delimiter=delimiter)
                for row in reader:
                    data.append(row)
                
                self.logger.debug(f"读取到{len(data)}行数据")
                return data
                
        except Exception as e:
            raise PlanningError(f"读取CSV文件失败: {e}")
    
    def _parse_csv_data(self, csv_data: List[Dict[str, str]]) -> List[Dict[str, Any]]:
        """解析CSV数据"""
        parsed_data = []
        
        for row_idx, row in enumerate(csv_data):
            try:
                # 应用列映射
                mapped_row = self._apply_column_mapping(row)
                
                # 根据格式类型解析
                if self.config.format_type == CSVFormat.STANDARD_PLOTS:
                    parsed_row = self._parse_standard_plot(mapped_row, row_idx)
                elif self.config.format_type == CSVFormat.GPS_COORDINATES:
                    parsed_row = self._parse_gps_coordinate(mapped_row, row_idx)
                elif self.config.format_type == CSVFormat.ROUTE_POINTS:
                    parsed_row = self._parse_route_point(mapped_row, row_idx)
                elif self.config.format_type == CSVFormat.SEEDING_PLAN:
                    parsed_row = self._parse_seeding_plan(mapped_row, row_idx)
                else:
                    parsed_row = self._parse_custom_format(mapped_row, row_idx)
                
                if parsed_row:
                    parsed_data.append(parsed_row)
                    self.stats["valid_rows"] += 1
                else:
                    self.stats["invalid_rows"] += 1
                    if not self.config.skip_invalid_rows:
                        raise PlanningError(f"第{row_idx + 1}行数据无效且skip_invalid_rows=False")
                
            except Exception as e:
                self.stats["invalid_rows"] += 1
                error_msg = f"第{row_idx + 1}行解析失败: {e}"
                self.logger.warning(error_msg)
                self.stats["errors"].append(error_msg)
                
                if not self.config.skip_invalid_rows:
                    raise PlanningError(error_msg)
        
        self.stats["total_rows"] = len(csv_data)
        return parsed_data
    
    def _apply_column_mapping(self, row: Dict[str, str]) -> Dict[str, str]:
        """应用列映射"""
        mapped_row = {}
        
        if self.config.column_mapping is None:
            return row  # 如果没有映射，返回原始数据
        
        for csv_column, data_column in self.config.column_mapping.items():
            if csv_column in row:
                mapped_row[data_column] = row[csv_column]
            elif data_column in row:
                mapped_row[data_column] = row[data_column]
        
        return mapped_row
    
    def _parse_standard_plot(self, row: Dict[str, Any], row_idx: int) -> Optional[Dict[str, Any]]:
        """解析标准小区格式"""
        try:
            plot_id = self._parse_int(row.get("plot_id"), "plot_id")
            start_x = self._parse_float(row.get("start_x"), "start_x")
            start_y = self._parse_float(row.get("start_y"), "start_y")
            length = self._parse_float(row.get("length"), "length")
            interval = self._parse_float(row.get("interval", "0.0"), "interval")
            density = self._parse_int(row.get("density", str(self.config.default_density)), "density")
            seed_type = row.get("seed_type", self.config.default_seed_type)
            
            if not all([plot_id is not None, start_x is not None, start_y is not None, length is not None]):
                return None
            
            return {
                "type": "plot",
                "plot_id": plot_id,
                "start_x": start_x,
                "start_y": start_y,
                "length": length,
                "interval": interval,
                "density": density,
                "seed_type": seed_type,
                "row_index": row_idx
            }
            
        except (ValueError, TypeError):
            return None
    
    def _parse_gps_coordinate(self, row: Dict[str, Any], row_idx: int) -> Optional[Dict[str, Any]]:
        """解析GPS坐标格式"""
        try:
            plot_id = self._parse_int(row.get("plot_id"), "plot_id")
            latitude = self._parse_float(row.get("latitude"), "latitude")
            longitude = self._parse_float(row.get("longitude"), "longitude")
            length = self._parse_float(row.get("length"), "length")
            width = self._parse_float(row.get("width", "0.0"), "width")
            density = self._parse_int(row.get("density", str(self.config.default_density)), "density")
            seed_type = row.get("seed_type", self.config.default_seed_type)
            
            if not all([plot_id is not None, latitude is not None, longitude is not None, length is not None]):
                return None
            
            # 如果提供了坐标系原点，进行坐标转换
            if self.config.coordinate_origin and latitude is not None and longitude is not None:
                origin_lat, origin_lon = self.config.coordinate_origin
                local_x, local_y = self._gps_to_local(latitude, longitude, (origin_lat, origin_lon))
            else:
                # 默认以第一个点为原点
                local_x = 0.0
                if latitude is not None and longitude is not None:
                    local_y = 0.0 if row_idx == 0 else self._calculate_distance_from_first_point(latitude, longitude, row_idx)
                else:
                    local_y = 0.0
            
            return {
                "type": "gps_plot",
                "plot_id": plot_id,
                "latitude": latitude,
                "longitude": longitude,
                "local_x": local_x,
                "local_y": local_y,
                "length": length,
                "width": width,
                "density": density,
                "seed_type": seed_type,
                "row_index": row_idx
            }
            
        except (ValueError, TypeError):
            return None
    
    def _parse_route_point(self, row: Dict[str, Any], row_idx: int) -> Optional[Dict[str, Any]]:
        """解析路线点格式"""
        try:
            sequence = self._parse_int(row.get("sequence", str(row_idx)), "sequence")
            latitude = self._parse_float(row.get("latitude"), "latitude")
            longitude = self._parse_float(row.get("longitude"), "longitude")
            heading = self._parse_float(row.get("heading", "0.0"), "heading")
            row_index = self._parse_int(row.get("row_index", "0"), "row_index")
            
            if not all([latitude is not None, longitude is not None]):
                return None
            
            return {
                "type": "route_point",
                "sequence": sequence,
                "latitude": latitude,
                "longitude": longitude,
                "heading": heading,
                "row_index": row_index,
                "point_index": row_idx
            }
            
        except (ValueError, TypeError):
            return None
    
    def _parse_seeding_plan(self, row: Dict[str, Any], row_idx: int) -> Optional[Dict[str, Any]]:
        """解析播种计划格式"""
        try:
            plan_id = row.get("plan_id", f"plan_{row_idx}")
            plot_id = self._parse_int(row.get("plot_id"), "plot_id")
            crop_type = row.get("crop_type", self.config.default_seed_type)
            area = self._parse_float(row.get("area"), "area")
            density = self._parse_int(row.get("density", str(self.config.default_density)), "density")
            seed_spacing = self._parse_float(row.get("seed_spacing", "0.2"), "seed_spacing")
            
            if not all([plot_id is not None, area is not None]):
                return None
            
            return {
                "type": "seeding_plan",
                "plan_id": plan_id,
                "plot_id": plot_id,
                "crop_type": crop_type,
                "area": area,
                "density": density,
                "seed_spacing": seed_spacing,
                "row_index": row_idx
            }
            
        except (ValueError, TypeError):
            return None
    
    def _parse_custom_format(self, row: Dict[str, Any], row_idx: int) -> Dict[str, Any]:
        """解析自定义格式"""
        return {
            "type": "custom",
            "raw_data": row,
            "row_index": row_idx
        }
    
    def _validate_data(self, parsed_data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """验证解析后的数据"""
        validated_data = []
        
        for item in parsed_data:
            try:
                if item["type"] == "plot":
                    if self._validate_plot(item):
                        validated_data.append(item)
                elif item["type"] == "gps_plot":
                    if self._validate_gps_plot(item):
                        validated_data.append(item)
                elif item["type"] == "route_point":
                    if self._validate_route_point(item):
                        validated_data.append(item)
                elif item["type"] == "seeding_plan":
                    if self._validate_seeding_plan(item):
                        validated_data.append(item)
                else:
                    validated_data.append(item)  # 自定义数据直接通过
                    
            except Exception as e:
                self.logger.warning(f"数据验证失败: {e}")
        
        return validated_data
    
    def _validate_plot(self, plot_data: Dict[str, Any]) -> bool:
        """验证小区数据"""
        if plot_data["plot_id"] <= 0:
            return False
        if plot_data["length"] <= 0:
            return False
        if plot_data["density"] <= 0:
            return False
        return True
    
    def _validate_gps_plot(self, gps_plot_data: Dict[str, Any]) -> bool:
        """验证GPS小区数据"""
        if gps_plot_data["plot_id"] <= 0:
            return False
        if not (-90 <= gps_plot_data["latitude"] <= 90):
            return False
        if not (-180 <= gps_plot_data["longitude"] <= 180):
            return False
        if gps_plot_data["length"] <= 0:
            return False
        return True
    
    def _validate_route_point(self, route_point_data: Dict[str, Any]) -> bool:
        """验证路线点数据"""
        if not (-90 <= route_point_data["latitude"] <= 90):
            return False
        if not (-180 <= route_point_data["longitude"] <= 180):
            return False
        if not (0 <= route_point_data["heading"] <= 360):
            return False
        return True
    
    def _validate_seeding_plan(self, plan_data: Dict[str, Any]) -> bool:
        """验证播种计划数据"""
        if not plan_data["plan_id"]:
            return False
        if plan_data["plot_id"] <= 0:
            return False
        if plan_data["area"] <= 0:
            return False
        return True
    
    def _transform_data(self, validated_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """转换数据为系统模型"""
        result = {
            "plots": [],
            "plans": [],
            "route_points": [],
            "ab_lines": [],
            "metadata": {}
        }
        
        for item in validated_data:
            try:
                if item["type"] == "plot":
                    plot = self._create_plot_from_data(item)
                    result["plots"].append(plot)
                    self.stats["imported_plots"] += 1
                    
                elif item["type"] == "gps_plot":
                    plot = self._create_gps_plot_from_data(item)
                    result["plots"].append(plot)
                    self.stats["imported_plots"] += 1
                    
                elif item["type"] == "route_point":
                    result["route_points"].append(item)
                    
                elif item["type"] == "seeding_plan":
                    plan = self._create_plan_from_data(item)
                    result["plans"].append(plan)
                    self.stats["imported_plans"] += 1
                    
            except Exception as e:
                self.logger.warning(f"数据转换失败: {e}")
        
        # 如果有路线点，生成AB线
        if result["route_points"]:
            result["ab_lines"] = self._generate_ab_lines(result["route_points"])
        
        # 添加元数据
        result["metadata"] = {
            "import_config": self.config.__dict__,
            "coordinate_system": self.config.coordinate_system,
            "import_timestamp": time.time()
        }
        
        return result
    
    def _create_plot_from_data(self, plot_data: Dict[str, Any]) -> Plot:
        """从数据创建小区对象"""
        return Plot(
            plot_id=plot_data["plot_id"],
            start_x=plot_data["start_x"],
            start_y=plot_data["start_y"],
            length=plot_data["length"],
            interval=plot_data["interval"],
            density=plot_data["density"],
            seed_type=plot_data["seed_type"],
            status=PlotStatus.PENDING
        )
    
    def _create_gps_plot_from_data(self, gps_plot_data: Dict[str, Any]) -> Plot:
        """从GPS数据创建小区对象"""
        return Plot(
            plot_id=gps_plot_data["plot_id"],
            start_x=gps_plot_data["local_x"],
            start_y=gps_plot_data["local_y"],
            length=gps_plot_data["length"],
            interval=gps_plot_data.get("width", 0.0),
            density=gps_plot_data["density"],
            seed_type=gps_plot_data["seed_type"],
            status=PlotStatus.PENDING
        )
    
    def _create_plan_from_data(self, plan_data: Dict[str, Any]) -> SeedPlan:
        """从数据创建播种计划对象"""
        return SeedPlan(
            plan_id=plan_data["plan_id"],
            name=f"导入计划 {plan_data['plan_id']}",
            description=f"从CSV导入的播种计划",
            route_type=RouteType.N_TYPE
        )
    
    def _generate_ab_lines(self, route_points: List[Dict[str, Any]]) -> List[ABLine]:
        """从路线点生成AB线"""
        if len(route_points) < 2:
            return []
        
        # 按序列号排序
        sorted_points = sorted(route_points, key=lambda x: x["sequence"])
        
        ab_lines = []
        
        # 生成每行的AB线
        current_row = -1
        row_points = []
        
        for point in sorted_points:
            if point["row_index"] != current_row:
                # 保存上一行的AB线
                if current_row >= 0 and len(row_points) >= 2:
                    ab_line = ABLine(
                        point_a=(row_points[0]["latitude"], row_points[0]["longitude"]),
                        point_b=(row_points[-1]["latitude"], row_points[-1]["longitude"]),
                        heading=row_points[0]["heading"]
                    )
                    ab_lines.append(ab_line)
                
                # 开始新行
                current_row = point["row_index"]
                row_points = []
            
            row_points.append(point)
        
        # 保存最后一行
        if len(row_points) >= 2:
            ab_line = ABLine(
                point_a=(row_points[0]["latitude"], row_points[0]["longitude"]),
                point_b=(row_points[-1]["latitude"], row_points[-1]["longitude"]),
                heading=row_points[0]["heading"]
            )
            ab_lines.append(ab_line)
        
        return ab_lines
    
    def _gps_to_local(self, lat: float, lon: float, origin: Tuple[float, float]) -> Tuple[float, float]:
        """GPS坐标转本地坐标"""
        origin_lat, origin_lon = origin
        
        # 简化的坐标转换
        earth_radius = 6371000
        dlat = lat - origin_lat
        dlon = lon - origin_lon
        
        # 转换为米
        x = dlon * earth_radius * math.cos(math.radians(origin_lat)) * math.pi / 180
        y = dlat * earth_radius * math.pi / 180
        
        return (x, y)
    
    def _calculate_distance_from_first_point(self, lat: float, lon: float, row_idx: int) -> float:
        """计算到第一个点的距离"""
        # 简化实现，实际应用中需要更精确的计算
        return row_idx * self.config.default_row_spacing
    
    def _parse_int(self, value: Any, field_name: str) -> Optional[int]:
        """解析整数"""
        try:
            if value is None or value == "":
                return None
            return int(float(value))
        except (ValueError, TypeError):
            raise ValueError(f"无效的整数格式: {field_name}={value}")
    
    def _parse_float(self, value: Any, field_name: str) -> Optional[float]:
        """解析浮点数"""
        try:
            if value is None or value == "":
                return None
            return float(value)
        except (ValueError, TypeError):
            raise ValueError(f"无效的浮点数格式: {field_name}={value}")
    
    def _update_stats(self):
        """更新统计信息"""
        self.stats.update({
            "success_rate": self.stats["valid_rows"] / max(self.stats["total_rows"], 1),
            "import_time": time.time()
        })
    
    def create_seed_plan_from_import(self, imported_data: Dict[str, Any]) -> SeedPlan:
        """从导入数据创建播种计划"""
        try:
            # 创建播种计划
            plan = SeedPlan(
                plan_id=f"imported_plan_{int(time.time())}",
                name="CSV导入的播种计划",
                description=f"从文件 {Path(self.config.file_path).name} 导入",
                route_type=RouteType.N_TYPE
            )
            
            # 添加小区
            for plot in imported_data["plots"]:
                plan.add_plot(plot)
            
            # 添加AB线
            if imported_data["ab_lines"]:
                plan.ab_line = imported_data["ab_lines"][0]  # 使用第一个AB线
            
            return plan
            
        except Exception as e:
            raise PlanningError(f"创建播种计划失败: {e}")
    
    def generate_route_from_import(self, imported_data: Dict[str, Any]) -> Optional[List]:
        """从导入数据生成路线"""
        try:
            if not imported_data["route_points"]:
                return None
            
            # 如果有GPS坐标，生成N型路线
            if self.config.coordinate_origin:
                config = NRouteConfig(
                    start_latitude=self.config.coordinate_origin[0],
                    start_longitude=self.config.coordinate_origin[1],
                    direction=RouteDirection.NORTH_SOUTH
                )
                generator = NRouteGenerator(config)
                return generator.generate_route()
            
            return None
            
        except Exception as e:
            self.logger.warning(f"生成路线失败: {e}")
            return None


# 添加math和time导入
import math
import time


# 便利函数
def create_csv_importer(file_path: str, format_type: CSVFormat = CSVFormat.STANDARD_PLOTS,
                       **kwargs) -> CSVImporter:
    """
    创建CSV导入器
    
    Args:
        file_path: CSV文件路径
        format_type: CSV格式类型
        **kwargs: 其他配置参数
        
    Returns:
        CSV导入器实例
    """
    config = ImportConfig(file_path=file_path, format_type=format_type, **kwargs)
    return CSVImporter(config)


def import_csv_plots(file_path: str, **kwargs) -> Tuple[List[Plot], Dict[str, Any]]:
    """
    便利函数：导入CSV小区数据
    
    Args:
        file_path: CSV文件路径
        **kwargs: 其他配置参数
        
    Returns:
        小区列表和导入统计
    """
    importer = create_csv_importer(file_path, CSVFormat.STANDARD_PLOTS, **kwargs)
    result = importer.import_data()
    
    if result["success"]:
        return result["data"]["plots"], result["stats"]
    else:
        raise PlanningError(f"导入失败: {result['error']}")


def import_gps_coordinates(file_path: str, **kwargs) -> Tuple[List[Plot], Dict[str, Any]]:
    """
    便利函数：导入GPS坐标数据
    
    Args:
        file_path: CSV文件路径
        **kwargs: 其他配置参数
        
    Returns:
        小区列表和导入统计
    """
    importer = create_csv_importer(file_path, CSVFormat.GPS_COORDINATES, **kwargs)
    result = importer.import_data()
    
    if result["success"]:
        return result["data"]["plots"], result["stats"]
    else:
        raise PlanningError(f"导入失败: {result['error']}")