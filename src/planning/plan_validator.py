"""
规划验证模块
验证播种规划数据的完整性和有效性
"""
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass
from enum import Enum
import math
import logging

from ..models.plot import Plot, PlotStatus
from ..models.seed_plan import SeedPlan, ABLine, RouteType
from .n_route_generator import NRouteGenerator, NRouteConfig, RoutePoint
from ..core.exceptions import PlanningError, handle_exception


class ValidationLevel(Enum):
    """验证级别"""
    BASIC = "basic"         # 基础验证
    STANDARD = "standard"   # 标准验证
    STRICT = "strict"       # 严格验证
    COMPREHENSIVE = "comprehensive"  # 全面验证


class ValidationResult(Enum):
    """验证结果"""
    PASS = "pass"           # 通过
    WARNING = "warning"     # 警告
    FAIL = "fail"           # 失败
    ERROR = "error"         # 错误


@dataclass
class ValidationIssue:
    """验证问题"""
    level: ValidationResult
    category: str           # 问题分类
    code: str              # 问题代码
    message: str           # 问题描述
    location: Optional[str] = None  # 问题位置
    suggestion: Optional[str] = None  # 建议解决方案
    plot_id: Optional[int] = None  # 相关小区ID
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "level": self.level.value,
            "category": self.category,
            "code": self.code,
            "message": self.message,
            "location": self.location,
            "suggestion": self.suggestion,
            "plot_id": self.plot_id
        }


@dataclass
class ValidationConfig:
    """验证配置"""
    level: ValidationLevel = ValidationLevel.STANDARD
    
    # 数据完整性检查
    check_plot_continuity: bool = True      # 检查小区连续性
    check_gps_coordinates: bool = True      # 检查GPS坐标
    check_seed_density: bool = True         # 检查播种密度
    check_plot_overlap: bool = True         # 检查小区重叠
    check_minimum_area: bool = True         # 检查最小面积
    
    # 路线验证
    check_route_feasibility: bool = True    # 检查路线可行性
    check_ab_line_consistency: bool = True  # 检查AB线一致性
    check_turning_radius: bool = True       # 检查转弯半径
    
    # 物理约束检查
    check_slope_limits: bool = False        # 检查坡度限制（需要地形数据）
    check_accessibility: bool = False       # 检查可通行性
    check_obstacles: bool = False          # 检查障碍物（需要障碍物数据）
    
    # 农艺要求检查
    check_crop_rotation: bool = False       # 检查作物轮作
    check_soil_conditions: bool = False     # 检查土壤条件（需要土壤数据）
    check_weather_constraints: bool = False # 检查天气约束
    
    # 容差设置
    position_tolerance: float = 1.0         # 位置容差(米)
    density_tolerance: float = 0.1          # 密度容差(10%)
    overlap_tolerance: float = 0.5          # 重叠容差(米)
    min_plot_area: float = 10.0            # 最小小区面积(平方米)
    max_plot_area: float = 10000.0         # 最大小区面积(平方米)
    
    # 输出设置
    generate_report: bool = True           # 生成验证报告
    stop_on_critical_error: bool = True    # 遇到严重错误时停止


class PlanValidator:
    """播种规划验证器"""
    
    def __init__(self, config: ValidationConfig, logger: Optional[logging.Logger] = None):
        """
        初始化规划验证器
        
        Args:
            config: 验证配置
            logger: 日志记录器
        """
        self.config = config
        self.logger = logger or logging.getLogger(__name__)
        self.issues: List[ValidationIssue] = []
        self.stats = {
            "total_plots": 0,
            "validated_plots": 0,
            "validation_time": 0.0,
            "checks_performed": 0
        }
    
    def validate_plan(self, plan: SeedPlan) -> Dict[str, Any]:
        """
        验证播种计划
        
        Args:
            plan: 播种计划
            
        Returns:
            验证结果字典
        """
        import time
        start_time = time.time()
        
        try:
            self.logger.info(f"开始验证播种计划: {plan.plan_id}")
            
            # 清空之前的验证结果
            self.issues.clear()
            self.stats = {
                "total_plots": len(plan.plots),
                "validated_plots": 0,
                "validation_time": 0.0,
                "checks_performed": 0
            }
            
            # 执行各种验证
            self._validate_basic_structure(plan)
            
            if self.config.level in [ValidationLevel.STANDARD, ValidationLevel.STRICT, ValidationLevel.COMPREHENSIVE]:
                self._validate_plot_data(plan)
                self._validate_gps_coordinates(plan)
                self._validate_seed_density(plan)
            
            if self.config.level in [ValidationLevel.STRICT, ValidationLevel.COMPREHENSIVE]:
                self._validate_plot_continuity(plan)
                self._validate_plot_overlap(plan)
                self._validate_ab_line(plan)
            
            if self.config.level == ValidationLevel.COMPREHENSIVE:
                self._validate_route_feasibility(plan)
                self._validate_physical_constraints(plan)
            
            # 检查严重错误
            critical_errors = [issue for issue in self.issues if issue.level == ValidationResult.ERROR]
            if critical_errors and self.config.stop_on_critical_error:
                self.logger.error(f"发现{len(critical_errors)}个严重错误，停止验证")
                return self._create_result(False, start_time)
            
            # 计算统计信息
            self.stats["validation_time"] = time.time() - start_time
            self.stats["validated_plots"] = self.stats["total_plots"]
            self.stats["checks_performed"] = len(self.issues)
            
            # 判断验证是否通过
            has_failures = any(issue.level in [ValidationResult.FAIL, ValidationResult.ERROR] 
                             for issue in self.issues)
            has_warnings = any(issue.level == ValidationResult.WARNING 
                             for issue in self.issues)
            
            success = not has_failures
            
            self.logger.info(f"验证完成: {'成功' if success else '失败'}, "
                           f"发现问题{len(self.issues)}个")
            
            return self._create_result(success, start_time)
            
        except Exception as e:
            self.logger.error(f"验证过程中发生错误: {e}")
            return self._create_result(False, start_time, str(e))
    
    def _validate_basic_structure(self, plan: SeedPlan):
        """验证基本结构"""
        # 检查计划ID
        if not plan.plan_id:
            self._add_issue(ValidationResult.ERROR, "structure", "MISSING_PLAN_ID",
                          "播种计划缺少ID", suggestion="为播种计划分配唯一的ID")
        
        # 检查小区列表
        if not plan.plots:
            self._add_issue(ValidationResult.ERROR, "structure", "NO_PLOTS",
                          "播种计划没有包含任何小区", suggestion="至少添加一个小区")
            return
        
        # 检查小区数量
        if len(plan.plots) > 1000:
            self._add_issue(ValidationResult.WARNING, "structure", "TOO_MANY_PLOTS",
                          f"小区数量过多({len(plan.plots)}个)，可能影响性能",
                          suggestion="考虑将大计划分割为多个小计划")
        
        # 检查路线类型
        if plan.route_type not in [RouteType.N_TYPE, RouteType.STRAIGHT, RouteType.ZIGZAG]:
            self._add_issue(ValidationResult.WARNING, "structure", "UNKNOWN_ROUTE_TYPE",
                          f"未知的路线类型: {plan.route_type}",
                          suggestion="使用支持的路线类型(N_TYPE, STRAIGHT, ZIGZAG)")
        
        self.stats["checks_performed"] += 1
    
    def _validate_plot_data(self, plan: SeedPlan):
        """验证小区数据"""
        for plot in plan.plots:
            self.stats["checks_performed"] += 1
            
            # 检查小区ID
            if plot.plot_id <= 0:
                self._add_issue(ValidationResult.ERROR, "plot_data", "INVALID_PLOT_ID",
                              f"小区ID无效: {plot.plot_id}", plot_id=plot.plot_id,
                              suggestion="小区ID必须为正整数")
            
            # 检查坐标
            if plot.start_x < 0 or plot.start_y < 0:
                self._add_issue(ValidationResult.WARNING, "plot_data", "NEGATIVE_COORDINATES",
                              f"小区坐标为负值: ({plot.start_x}, {plot.start_y})", plot_id=plot.plot_id,
                              suggestion="检查坐标系设置是否正确")
            
            # 检查长度
            if plot.length <= 0:
                self._add_issue(ValidationResult.ERROR, "plot_data", "INVALID_LENGTH",
                              f"小区长度无效: {plot.length}", plot_id=plot.plot_id,
                              suggestion="小区长度必须大于0")
            elif plot.length > 1000:
                self._add_issue(ValidationResult.WARNING, "plot_data", "VERY_LONG_PLOT",
                              f"小区长度异常: {plot.length}m", plot_id=plot.plot_id,
                              suggestion="确认小区长度是否合理")
            
            # 检查间隔
            if plot.interval < 0:
                self._add_issue(ValidationResult.WARNING, "plot_data", "NEGATIVE_INTERVAL",
                              f"小区间隔为负值: {plot.interval}", plot_id=plot.plot_id,
                              suggestion="小区间隔应该大于等于0")
            
            # 检查密度
            if plot.density <= 0:
                self._add_issue(ValidationResult.ERROR, "plot_data", "INVALID_DENSITY",
                              f"播种密度无效: {plot.density}", plot_id=plot.plot_id,
                              suggestion="播种密度必须大于0")
            elif plot.density > 100000:
                self._add_issue(ValidationResult.WARNING, "plot_data", "VERY_HIGH_DENSITY",
                              f"播种密度过高: {plot.density}粒/米", plot_id=plot.plot_id,
                              suggestion="确认播种密度是否合理")
            
            # 检查种子类型
            if not plot.seed_type or plot.seed_type.strip() == "":
                self._add_issue(ValidationResult.WARNING, "plot_data", "MISSING_SEED_TYPE",
                              "小区缺少种子类型", plot_id=plot.plot_id,
                              suggestion="为小区指定种子类型")
    
    def _validate_gps_coordinates(self, plan: SeedPlan):
        """验证GPS坐标"""
        if not self.config.check_gps_coordinates:
            return
        
        # 如果有AB线，验证AB线坐标
        if plan.ab_line:
            self._validate_ab_line_coordinates(plan.ab_line)
        
        self.stats["checks_performed"] += 1
    
    def _validate_ab_line_coordinates(self, ab_line: ABLine):
        """验证AB线坐标"""
        lat1, lon1 = ab_line.point_a
        lat2, lon2 = ab_line.point_b
        
        # 检查坐标范围
        if not (-90 <= lat1 <= 90) or not (-90 <= lat2 <= 90):
            self._add_issue(ValidationResult.ERROR, "gps_coordinates", "INVALID_LATITUDE",
                          f"AB线纬度坐标无效: {lat1}, {lat2}",
                          suggestion="纬度必须在-90到90度之间")
        
        if not (-180 <= lon1 <= 180) or not (-180 <= lon2 <= 180):
            self._add_issue(ValidationResult.ERROR, "gps_coordinates", "INVALID_LONGITUDE",
                          f"AB线经度坐标无效: {lon1}, {lon2}",
                          suggestion="经度必须在-180到180度之间")
        
        # 检查AB线长度
        distance = self._calculate_gps_distance(lat1, lon1, lat2, lon2)
        if distance < 10:
            self._add_issue(ValidationResult.WARNING, "gps_coordinates", "VERY_SHORT_AB_LINE",
                          f"AB线长度过短: {distance:.1f}m",
                          suggestion="AB线长度应至少10米")
        elif distance > 10000:
            self._add_issue(ValidationResult.WARNING, "gps_coordinates", "VERY_LONG_AB_LINE",
                          f"AB线长度过长: {distance:.1f}m",
                          suggestion="确认AB线长度是否合理")
        
        self.stats["checks_performed"] += 1
    
    def _validate_seed_density(self, plan: SeedPlan):
        """验证播种密度"""
        if not self.config.check_seed_density:
            return
        
        density_stats = {}
        for plot in plan.plots:
            seed_type = plot.seed_type
            if seed_type not in density_stats:
                density_stats[seed_type] = []
            density_stats[seed_type].append(plot.density)
        
        # 检查每种种子类型的密度一致性
        for seed_type, densities in density_stats.items():
            if len(densities) > 1:
                avg_density = sum(densities) / len(densities)
                for density in densities:
                    if abs(density - avg_density) / avg_density > self.config.density_tolerance:
                        self._add_issue(ValidationResult.WARNING, "seed_density", "INCONSISTENT_DENSITY",
                                      f"种子类型'{seed_type}'的播种密度不一致: {density} vs {avg_density:.0f}",
                                      suggestion="统一同一作物类型的播种密度")
                        break
        
        self.stats["checks_performed"] += 1
    
    def _validate_plot_continuity(self, plan: SeedPlan):
        """验证小区连续性"""
        if not self.config.check_plot_continuity:
            return
        
        # 按ID排序小区
        sorted_plots = sorted(plan.plots, key=lambda p: p.plot_id)
        
        # 检查ID连续性
        expected_id = sorted_plots[0].plot_id if sorted_plots else 1
        missing_ids = []
        
        for plot in sorted_plots:
            if plot.plot_id != expected_id:
                missing_ids.extend(range(expected_id, plot.plot_id))
            expected_id = plot.plot_id + 1
        
        if missing_ids:
            self._add_issue(ValidationResult.WARNING, "continuity", "MISSING_PLOT_IDS",
                          f"缺失小区ID: {missing_ids}",
                          suggestion="检查是否有遗漏的小区或ID错误")
        
        # 检查坐标连续性
        for i in range(len(sorted_plots) - 1):
            curr_plot = sorted_plots[i]
            next_plot = sorted_plots[i + 1]
            
            # 计算距离
            distance = math.sqrt((next_plot.start_x - curr_plot.end_x)**2 + 
                               (next_plot.start_y - curr_plot.end_y)**2)
            
            if distance > self.config.position_tolerance * 2:
                self._add_issue(ValidationResult.WARNING, "continuity", "LARGE_GAP",
                              f"小区{next_plot.plot_id}与前一小区距离过大: {distance:.1f}m",
                              plot_id=next_plot.plot_id,
                              suggestion="检查小区坐标是否连续")
        
        self.stats["checks_performed"] += 1
    
    def _validate_plot_overlap(self, plan: SeedPlan):
        """验证小区重叠"""
        if not self.config.check_plot_overlap:
            return
        
        # 检查小区之间的重叠（简化实现）
        sorted_plots = sorted(plan.plots, key=lambda p: p.start_x)
        
        for i in range(len(sorted_plots)):
            for j in range(i + 1, len(sorted_plots)):
                plot1 = sorted_plots[i]
                plot2 = sorted_plots[j]
                
                # 检查是否在同一行（y坐标相近）
                if abs(plot1.start_y - plot2.start_y) < self.config.overlap_tolerance:
                    # 检查x坐标是否重叠
                    if (plot1.start_x <= plot2.start_x <= plot1.start_x + plot1.length or
                        plot2.start_x <= plot1.start_x <= plot2.start_x + plot2.length):
                        
                        overlap_length = min(plot1.start_x + plot1.length, 
                                           plot2.start_x + plot2.length) - max(plot1.start_x, plot2.start_x)
                        
                        if overlap_length > self.config.overlap_tolerance:
                            self._add_issue(ValidationResult.WARNING, "overlap", "PLOT_OVERLAP",
                                          f"小区{plot1.plot_id}和{plot2.plot_id}存在重叠，重叠长度: {overlap_length:.1f}m",
                                          plot_id=plot1.plot_id,
                                          suggestion="调整小区位置避免重叠")
        
        self.stats["checks_performed"] += 1
    
    def _validate_ab_line(self, plan: SeedPlan):
        """验证AB线"""
        if not self.config.check_ab_line_consistency:
            return
        
        if not plan.ab_line:
            self._add_issue(ValidationResult.WARNING, "ab_line", "NO_AB_LINE",
                          "播种计划没有定义AB线",
                          suggestion="定义AB线以提高导航精度")
            return
        
        # 检查AB线与小区的对应关系
        if len(plan.plots) > 0:
            # 简化验证：检查AB线方向是否与小区布局一致
            ab_line = plan.ab_line
            lat1, lon1 = ab_line.point_a
            lat2, lon2 = ab_line.point_b
            
            # 计算AB线方位角
            ab_bearing = self._calculate_bearing(lat1, lon1, lat2, lon2)
            
            # 检查是否接近东西向或南北向
            if not (abs(ab_bearing) < 10 or abs(ab_bearing - 90) < 10 or 
                   abs(ab_bearing - 180) < 10 or abs(ab_bearing - 270) < 10):
                self._add_issue(ValidationResult.WARNING, "ab_line", "NON_ORTHOGONAL_AB_LINE",
                              f"AB线方位角异常: {ab_bearing:.1f}°",
                              suggestion="AB线最好为东西向或南北向")
        
        self.stats["checks_performed"] += 1
    
    def _validate_route_feasibility(self, plan: SeedPlan):
        """验证路线可行性"""
        if not self.config.check_route_feasibility:
            return
        
        # 如果有路线点，验证路线（使用getattr安全获取）
        route_points = getattr(plan, 'route_points', None)
        if route_points and len(route_points) > 0:
            self._validate_route_points(route_points)
        
        # 生成测试路线
        if len(plan.plots) > 0:
            try:
                self._generate_test_route(plan)
            except Exception as e:
                self._add_issue(ValidationResult.WARNING, "route", "ROUTE_GENERATION_FAILED",
                              f"路线生成失败: {e}",
                              suggestion="检查小区数据格式和参数设置")
        
        self.stats["checks_performed"] += 1
    
    def _validate_route_points(self, route_points: List[RoutePoint]):
        """验证路线点"""
        if len(route_points) < 2:
            self._add_issue(ValidationResult.ERROR, "route", "INSUFFICIENT_ROUTE_POINTS",
                          "路线点不足，无法形成有效路线",
                          suggestion="至少需要2个路线点")
            return
        
        # 检查点间距
        for i in range(1, len(route_points)):
            prev_point = route_points[i-1]
            curr_point = route_points[i]
            
            distance = self._calculate_gps_distance(
                prev_point.latitude, prev_point.longitude,
                curr_point.latitude, curr_point.longitude
            )
            
            if distance > 100:  # 点间距过大
                self._add_issue(ValidationResult.WARNING, "route", "LARGE_POINT_SPACING",
                              f"路线点间距过大: {distance:.1f}m",
                              suggestion="增加中间点或调整点位置")
        
        # 检查航向角变化
        for i in range(1, len(route_points) - 1):
            prev_point = route_points[i-1]
            curr_point = route_points[i]
            next_point = route_points[i+1]
            
            # 计算航向角变化
            bearing1 = self._calculate_bearing(
                prev_point.latitude, prev_point.longitude,
                curr_point.latitude, curr_point.longitude
            )
            bearing2 = self._calculate_bearing(
                curr_point.latitude, curr_point.longitude,
                next_point.latitude, next_point.longitude
            )
            
            angle_diff = abs(bearing2 - bearing1)
            if angle_diff > 180:
                angle_diff = 360 - angle_diff
            
            if angle_diff > 90:  # 航向角变化过大
                self._add_issue(ValidationResult.WARNING, "route", "SHARP_TURN",
                              f"路线存在急转弯: {angle_diff:.1f}°",
                              suggestion="增加转弯点或调整路线")
        
        self.stats["checks_performed"] += 1
    
    def _generate_test_route(self, plan: SeedPlan):
        """生成测试路线"""
        if len(plan.plots) == 0:
            return
        
        # 使用第一个小区的坐标作为起始点
        first_plot = min(plan.plots, key=lambda p: p.plot_id)
        
        config = NRouteConfig(
            start_latitude=0.0,  # 简化处理，实际应该使用真实GPS坐标
            start_longitude=0.0,
            plot_length=100.0,
            plot_width=50.0,
            row_spacing=0.6
        )
        
        generator = NRouteGenerator(config)
        route_points = generator.generate_route()
        
        if len(route_points) < 2:
            raise Exception("生成的路线点不足")
    
    def _validate_physical_constraints(self, plan: SeedPlan):
        """验证物理约束"""
        # 这里可以实现更复杂的物理约束检查
        # 例如：坡度检查、土壤条件检查等
        
        self.stats["checks_performed"] += 1
    
    def _add_issue(self, level: ValidationResult, category: str, code: str, 
                  message: str, location: Optional[str] = None, 
                  suggestion: Optional[str] = None, plot_id: Optional[int] = None):
        """添加验证问题"""
        issue = ValidationIssue(
            level=level,
            category=category,
            code=code,
            message=message,
            location=location,
            suggestion=suggestion,
            plot_id=plot_id
        )
        
        self.issues.append(issue)
        
        # 记录到日志
        if level == ValidationResult.ERROR:
            self.logger.error(f"[{category}] {code}: {message}")
        elif level == ValidationResult.FAIL:
            self.logger.error(f"[{category}] {code}: {message}")
        elif level == ValidationResult.WARNING:
            self.logger.warning(f"[{category}] {code}: {message}")
        else:
            self.logger.info(f"[{category}] {code}: {message}")
    
    def _create_result(self, success: bool, start_time: float, error: Optional[str] = None) -> Dict[str, Any]:
        """创建验证结果"""
        import time
        
        result = {
            "success": success,
            "plan_id": getattr(self, '_current_plan_id', 'unknown'),
            "total_issues": len(self.issues),
            "issues": [issue.to_dict() for issue in self.issues],
            "stats": self.stats.copy(),
            "validation_time": time.time() - start_time,
            "config": self.config.__dict__
        }
        
        if error:
            result["error"] = error
        
        # 按严重程度分类问题
        errors = [issue for issue in self.issues if issue.level == ValidationResult.ERROR]
        failures = [issue for issue in self.issues if issue.level == ValidationResult.FAIL]
        warnings = [issue for issue in self.issues if issue.level == ValidationResult.WARNING]
        
        result["summary"] = {
            "errors": len(errors),
            "failures": len(failures),
            "warnings": len(warnings),
            "passed": len([issue for issue in self.issues if issue.level == ValidationResult.PASS])
        }
        
        # 生成报告
        if self.config.generate_report:
            result["report"] = self._generate_report()
        
        return result
    
    def _generate_report(self) -> str:
        """生成验证报告"""
        report_lines = []
        report_lines.append("=" * 60)
        report_lines.append("播种规划验证报告")
        report_lines.append("=" * 60)
        
        # 统计信息
        errors = len([i for i in self.issues if i.level == ValidationResult.ERROR])
        failures = len([i for i in self.issues if i.level == ValidationResult.FAIL])
        warnings = len([i for i in self.issues if i.level == ValidationResult.WARNING])
        
        report_lines.append(f"验证结果统计:")
        report_lines.append(f"  错误: {errors}")
        report_lines.append(f"  失败: {failures}")
        report_lines.append(f"  警告: {warnings}")
        report_lines.append(f"  总计: {len(self.issues)}")
        report_lines.append("")
        
        # 详细问题列表
        if self.issues:
            report_lines.append("详细问题列表:")
            report_lines.append("-" * 40)
            
            for issue in self.issues:
                level_name = {
                    ValidationResult.ERROR: "错误",
                    ValidationResult.FAIL: "失败", 
                    ValidationResult.WARNING: "警告",
                    ValidationResult.PASS: "通过"
                }[issue.level]
                
                report_lines.append(f"[{level_name}] {issue.category}.{issue.code}")
                report_lines.append(f"  消息: {issue.message}")
                if issue.plot_id:
                    report_lines.append(f"  小区ID: {issue.plot_id}")
                if issue.location:
                    report_lines.append(f"  位置: {issue.location}")
                if issue.suggestion:
                    report_lines.append(f"  建议: {issue.suggestion}")
                report_lines.append("")
        
        return "\n".join(report_lines)
    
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
    
    def _calculate_bearing(self, lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        """计算从点1到点2的方位角"""
        dlon = math.radians(lon2 - lon1)
        lat1_rad = math.radians(lat1)
        lat2_rad = math.radians(lat2)
        
        y = math.sin(dlon) * math.cos(lat2_rad)
        x = (math.cos(lat1_rad) * math.sin(lat2_rad) - 
             math.sin(lat1_rad) * math.cos(lat2_rad) * math.cos(dlon))
        
        bearing = math.atan2(y, x)
        return (math.degrees(bearing) + 360) % 360
    
    def get_issues_by_level(self, level: ValidationResult) -> List[ValidationIssue]:
        """获取指定级别的验证问题"""
        return [issue for issue in self.issues if issue.level == level]
    
    def get_issues_by_category(self, category: str) -> List[ValidationIssue]:
        """获取指定分类的验证问题"""
        return [issue for issue in self.issues if issue.category == category]
    
    def get_validation_summary(self) -> Dict[str, Any]:
        """获取验证摘要"""
        return {
            "total_issues": len(self.issues),
            "errors": len([i for i in self.issues if i.level == ValidationResult.ERROR]),
            "failures": len([i for i in self.issues if i.level == ValidationResult.FAIL]),
            "warnings": len([i for i in self.issues if i.level == ValidationResult.WARNING]),
            "passed_checks": len([i for i in self.issues if i.level == ValidationResult.PASS]),
            "validation_level": self.config.level.value,
            "stats": self.stats
        }


# 便利函数
def create_plan_validator(level: ValidationLevel = ValidationLevel.STANDARD,
                         **kwargs) -> PlanValidator:
    """
    创建播种规划验证器
    
    Args:
        level: 验证级别
        **kwargs: 其他配置参数
        
    Returns:
        播种规划验证器实例
    """
    config = ValidationConfig(level=level, **kwargs)
    return PlanValidator(config)


def validate_seed_plan(plan: SeedPlan, level: ValidationLevel = ValidationLevel.STANDARD,
                      **kwargs) -> Dict[str, Any]:
    """
    便利函数：验证播种计划
    
    Args:
        plan: 播种计划
        level: 验证级别
        **kwargs: 其他配置参数
        
    Returns:
        验证结果字典
    """
    validator = create_plan_validator(level, **kwargs)
    return validator.validate_plan(plan)


def quick_validate_plots(plots: List[Plot]) -> Dict[str, Any]:
    """
    快速验证小区列表
    
    Args:
        plots: 小区列表
        
    Returns:
        验证结果字典
    """
    # 创建简单的播种计划
    plan = SeedPlan(plan_id="quick_validation")
    for plot in plots:
        plan.add_plot(plot)
    
    # 执行基础验证
    validator = create_plan_validator(ValidationLevel.BASIC)
    return validator.validate_plan(plan)