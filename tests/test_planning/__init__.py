"""
播种规划模块测试
"""
import unittest
import tempfile
import os
import csv
from typing import List, Dict
from unittest.mock import Mock, patch
from tests import BaseTestCase, MockDataGenerator
from src.planning.csv_importer import (
    CSVImporter, ImportConfig, ImportMode, CSVFormat,
    create_csv_importer, import_csv_plots, import_gps_coordinates
)
from src.planning.n_route_generator import (
    NRouteGenerator, NRouteConfig, RoutePoint, RouteDirection, TurnDirection,
    create_n_route_generator, generate_simple_n_route
)
from src.models.seed_plan import SeedPlan, ABLine, RouteType
from src.models.plot import Plot, PlotStatus


class TestABLine(BaseTestCase):
    """AB线模型测试"""
    
    def test_ab_line_creation(self):
        """测试AB线创建"""
        ab_line = ABLine(
            point_a=(39.9042, 116.4074),  # 北京
            point_b=(31.2304, 121.4737),  # 上海
            heading=90.0
        )
        
        self.assertEqual(ab_line.point_a, (39.9042, 116.4074))
        self.assertEqual(ab_line.point_b, (31.2304, 121.4737))
        self.assertEqual(ab_line.heading, 90.0)
        self.assertIsNotNone(ab_line.created_at)
    
    def test_ab_line_length_calculation(self):
        """测试AB线长度计算"""
        # 创建一个短距离的AB线用于测试
        ab_line = ABLine(
            point_a=(39.9042, 116.4074),
            point_b=(39.9042 + 0.001, 116.4074),  # 向北约111米
            heading=0.0
        )
        
        # 计算长度，应该约为111米
        length = ab_line.length
        self.assertGreater(length, 100)  # 至少100米
        self.assertLess(length, 130)     # 最多130米
    
    def test_ab_line_bearing_calculation(self):
        """测试AB线方位角计算"""
        # 北向的AB线
        ab_line_north = ABLine(
            point_a=(39.9042, 116.4074),
            point_b=(39.9142, 116.4074),  # 北向
            heading=0.0
        )
        
        bearing = ab_line_north.bearing
        # 使用断言组合正确的方式
        self.assertTrue(bearing > 350 or bearing < 10 or bearing == 0.0)  # 应该接近0度
        
        # 东向的AB线
        ab_line_east = ABLine(
            point_a=(39.9042, 116.4074),
            point_b=(39.9042, 116.4174),  # 东向
            heading=90.0
        )
        
        bearing = ab_line_east.bearing
        self.assertGreater(bearing, 80)
        self.assertLess(bearing, 100)  # 应该接近90度
    
    def test_ab_line_serialization(self):
        """测试AB线序列化"""
        ab_line = ABLine(
            point_a=(39.9042, 116.4074),
            point_b=(31.2304, 121.4737),
            heading=90.0
        )
        
        # 转换为字典
        data_dict = ab_line.to_dict()
        self.assertIn("point_a", data_dict)
        self.assertIn("point_b", data_dict)
        self.assertIn("heading", data_dict)
        self.assertIn("length", data_dict)
        self.assertIn("bearing", data_dict)
        
        # 从字典恢复
        restored = ABLine.from_dict(data_dict)
        self.assertEqual(restored.point_a, ab_line.point_a)
        self.assertEqual(restored.point_b, ab_line.point_b)
        self.assertEqual(restored.heading, ab_line.heading)


class TestSeedPlan(BaseTestCase):
    """播种规划模型测试"""
    
    def setUp(self):
        super().setUp()
        self.seed_plan = SeedPlan(
            plan_id="test_plan_001",
            name="测试播种规划",
            description="用于测试的播种规划"
        )
    
    def test_seed_plan_creation(self):
        """测试播种规划创建"""
        self.assertEqual(self.seed_plan.plan_id, "test_plan_001")
        self.assertEqual(self.seed_plan.name, "测试播种规划")
        self.assertEqual(self.seed_plan.description, "用于测试的播种规划")
        self.assertEqual(self.seed_plan.route_type, RouteType.N_TYPE)
        self.assertEqual(len(self.seed_plan.plots), 0)
        self.assertIsNone(self.seed_plan.ab_line)
    
    def test_plot_management(self):
        """测试小区管理"""
        # 添加小区
        plot1 = Plot(
            plot_id=1,
            start_x=0.0,
            start_y=0.0,
            length=5.0,
            interval=1.0,
            density=25,
            seed_type="type_a"
        )
        
        plot2 = Plot(
            plot_id=2,
            start_x=6.0,
            start_y=0.0,
            length=5.0,
            interval=1.0,
            density=30,
            seed_type="type_b"
        )
        
        self.seed_plan.add_plot(plot1)
        self.seed_plan.add_plot(plot2)
        
        self.assertEqual(len(self.seed_plan.plots), 2)
        self.assertEqual(self.seed_plan.total_plots, 2)
        
        # 获取指定小区
        retrieved_plot = self.seed_plan.get_plot(1)
        self.assertIsNotNone(retrieved_plot)
        if retrieved_plot is not None:
            self.assertEqual(retrieved_plot.plot_id, 1)
        
        # 按种子类型获取小区
        type_a_plots = self.seed_plan.get_plots_by_seed_type("type_a")
        self.assertEqual(len(type_a_plots), 1)
        self.assertEqual(type_a_plots[0].seed_type, "type_a")
        
        # 移除小区
        success = self.seed_plan.remove_plot(1)
        self.assertTrue(success)
        self.assertEqual(len(self.seed_plan.plots), 1)
        
        # 移除不存在的小区
        success = self.seed_plan.remove_plot(999)
        self.assertFalse(success)
    
    def test_statistics_calculation(self):
        """测试统计计算"""
        # 添加测试小区
        plots_data = [
            (1, 0.0, 0.0, 5.0, 1.0, 25, "type_a"),
            (2, 6.0, 0.0, 5.0, 1.0, 30, "type_b"),
            (3, 12.0, 0.0, 3.0, 1.0, 20, "type_a"),
        ]
        
        for plot_id, start_x, start_y, length, interval, density, seed_type in plots_data:
            plot = Plot(
                plot_id=plot_id,
                start_x=start_x,
                start_y=start_y,
                length=length,
                interval=interval,
                density=density,
                seed_type=seed_type
            )
            self.seed_plan.add_plot(plot)
        
        # 测试总面积
        expected_area = 5.0 + 5.0 + 3.0  # 13.0平方米
        self.assertAlmostEqual(self.seed_plan.total_area, expected_area, places=2)
        
        # 测试总播种粒数
        expected_seeds = 5*25 + 5*30 + 3*20  # 125 + 150 + 60 = 335粒
        self.assertEqual(self.seed_plan.total_seeds, expected_seeds)
        
        # 测试种子类型
        expected_types = ["type_a", "type_b"]
        self.assertEqual(set(self.seed_plan.seed_types), set(expected_types))
    
    def test_progress_calculation(self):
        """测试进度计算"""
        # 添加测试小区
        for i in range(3):
            plot = Plot(
                plot_id=i+1,
                start_x=i*6.0,
                start_y=0.0,
                length=5.0,
                interval=1.0,
                density=25,
                seed_type=f"type_{i+1}"
            )
            self.seed_plan.add_plot(plot)
        
        # 初始进度为0
        self.assertEqual(self.seed_plan.calculate_progress(), 0.0)
        
        # 完成一个小区的状态
        self.seed_plan.plots[0].status = PlotStatus.COMPLETED
        progress = self.seed_plan.calculate_progress()
        self.assertAlmostEqual(progress, 1.0/3.0, places=2)
        
        # 完成两个小区
        self.seed_plan.plots[1].status = PlotStatus.COMPLETED
        progress = self.seed_plan.calculate_progress()
        self.assertAlmostEqual(progress, 2.0/3.0, places=2)
    
    def test_plot_sorting(self):
        """测试小区排序"""
        # 添加乱序的小区
        plots_data = [(3, 12.0), (1, 0.0), (2, 6.0)]
        for plot_id, start_x in plots_data:
            plot = Plot(
                plot_id=plot_id,
                start_x=start_x,
                start_y=0.0,
                length=5.0,
                interval=1.0,
                density=25,
                seed_type="type_a"
            )
            self.seed_plan.add_plot(plot)
        
        # 验证初始顺序
        self.assertEqual(self.seed_plan.plots[0].plot_id, 3)
        self.assertEqual(self.seed_plan.plots[1].plot_id, 1)
        self.assertEqual(self.seed_plan.plots[2].plot_id, 2)
        
        # 排序后验证
        self.seed_plan.sort_plots_by_sequence()
        self.assertEqual(self.seed_plan.plots[0].plot_id, 1)
        self.assertEqual(self.seed_plan.plots[1].plot_id, 2)
        self.assertEqual(self.seed_plan.plots[2].plot_id, 3)
    
    def test_serialization(self):
        """测试序列化"""
        # 添加测试数据
        plot = Plot(
            plot_id=1,
            start_x=0.0,
            start_y=0.0,
            length=5.0,
            interval=1.0,
            density=25,
            seed_type="type_a"
        )
        self.seed_plan.add_plot(plot)
        self.seed_plan.ab_line = ABLine(
            point_a=(39.9042, 116.4074),
            point_b=(39.9142, 116.4074)
        )
        
        # 转换为字典
        data_dict = self.seed_plan.to_dict()
        
        self.assertIn("plan_id", data_dict)
        self.assertIn("plots", data_dict)
        self.assertIn("ab_line", data_dict)
        self.assertIn("total_plots", data_dict)
        self.assertIn("total_area", data_dict)
        self.assertIn("total_seeds", data_dict)
        self.assertIn("progress", data_dict)
        
        # 从字典恢复
        restored = SeedPlan.from_dict(data_dict)
        self.assertEqual(restored.plan_id, self.seed_plan.plan_id)
        self.assertEqual(restored.name, self.seed_plan.name)
        self.assertEqual(len(restored.plots), len(self.seed_plan.plots))
        self.assertIsNotNone(restored.ab_line)


class TestNRouteConfig(BaseTestCase):
    """N型路线配置测试"""
    
    def test_default_config(self):
        """测试默认配置"""
        config = NRouteConfig()
        
        self.assertEqual(config.start_latitude, 0.0)
        self.assertEqual(config.start_longitude, 0.0)
        self.assertEqual(config.direction, RouteDirection.NORTH_SOUTH)
        self.assertEqual(config.plot_length, 100.0)
        self.assertEqual(config.plot_width, 50.0)
        self.assertEqual(config.row_spacing, 0.6)
        self.assertEqual(config.turn_radius, 5.0)
        self.assertEqual(config.point_spacing, 1.0)
    
    def test_custom_config(self):
        """测试自定义配置"""
        config = NRouteConfig(
            start_latitude=39.9042,
            start_longitude=116.4074,
            direction=RouteDirection.EAST_WEST,
            plot_length=200.0,
            plot_width=100.0,
            row_spacing=0.8
        )
        
        self.assertEqual(config.start_latitude, 39.9042)
        self.assertEqual(config.start_longitude, 116.4074)
        self.assertEqual(config.direction, RouteDirection.EAST_WEST)
        self.assertEqual(config.plot_length, 200.0)
        self.assertEqual(config.plot_width, 100.0)
        self.assertEqual(config.row_spacing, 0.8)


class TestNRouteGenerator(BaseTestCase):
    """N型路线生成器测试"""
    
    def setUp(self):
        super().setUp()
        self.config = NRouteConfig(
            start_latitude=39.9042,
            start_longitude=116.4074,
            plot_length=100.0,  # 100米长
            plot_width=20.0,    # 20米宽
            row_spacing=2.0,    # 2米行距
            point_spacing=5.0   # 5米点距
        )
        self.generator = NRouteGenerator(self.config)
    
    def test_generator_initialization(self):
        """测试生成器初始化"""
        self.assertIsInstance(self.generator, NRouteGenerator)
        self.assertEqual(self.generator.config, self.config)
        self.assertEqual(len(self.generator.route_points), 0)
        self.assertEqual(self.generator.total_distance, 0.0)
    
    def test_route_generation(self):
        """测试路线生成"""
        route_points = self.generator.generate_route()
        
        self.assertGreater(len(route_points), 0)
        self.assertIsInstance(route_points[0], RoutePoint)
        self.assertGreater(self.generator.total_distance, 0)
        
        # 检查基本属性
        for point in route_points:
            self.assertIsInstance(point.latitude, float)
            self.assertIsInstance(point.longitude, float)
            self.assertIsInstance(point.heading, float)
            self.assertIsInstance(point.row_index, int)
            self.assertIsInstance(point.point_index, int)
    
    def test_north_south_direction(self):
        """测试南北向路线"""
        config_ns = NRouteConfig(
            start_latitude=39.9042,
            start_longitude=116.4074,
            direction=RouteDirection.NORTH_SOUTH,
            plot_length=100.0,
            plot_width=20.0,
            row_spacing=2.0
        )
        
        generator_ns = NRouteGenerator(config_ns)
        route_points = generator_ns.generate_route()
        
        self.assertGreater(len(route_points), 0)
        
        # 检查航向角
        for point in route_points:
            # 南北向路线，航向角应该是180度
            self.assertEqual(point.heading, 180.0)
    
    def test_east_west_direction(self):
        """测试东西向路线"""
        config_ew = NRouteConfig(
            start_latitude=39.9042,
            start_longitude=116.4074,
            direction=RouteDirection.EAST_WEST,
            plot_length=100.0,
            plot_width=20.0,
            row_spacing=2.0
        )
        
        generator_ew = NRouteGenerator(config_ew)
        route_points = generator_ew.generate_route()
        
        self.assertGreater(len(route_points), 0)
        
        # 检查航向角
        for point in route_points:
            # 东西向路线，航向角应该是270度
            self.assertEqual(point.heading, 270.0)
    
    def test_row_indexing(self):
        """测试行索引"""
        route_points = self.generator.generate_route()
        
        # 检查行索引
        row_indices = [point.row_index for point in route_points]
        self.assertGreater(len(set(row_indices)), 1)  # 应该有多个行
        
        # 检查行数计算
        expected_rows = int(self.config.plot_width / self.config.row_spacing) + 1
        max_row_index = max(row_indices)
        self.assertEqual(max_row_index + 1, expected_rows)
    
    def test_turning_points(self):
        """测试转弯点"""
        route_points = self.generator.generate_route()
        
        # 检查是否有转弯点
        turn_points = [p for p in route_points if p.is_turn_point]
        self.assertGreater(len(turn_points), 0)
        
        # 检查转弯点属性
        for turn_point in turn_points:
            self.assertIsNotNone(turn_point.turn_direction)
            self.assertIn(turn_point.turn_direction, [TurnDirection.LEFT, TurnDirection.RIGHT])
    
    def test_route_statistics(self):
        """测试路线统计"""
        route_points = self.generator.generate_route()
        stats = self.generator.get_route_statistics()
        
        self.assertIn("total_points", stats)
        self.assertIn("total_distance", stats)
        self.assertIn("num_rows", stats)
        self.assertIn("num_turn_points", stats)
        self.assertIn("estimated_area", stats)
        self.assertIn("bounds", stats)
        
        self.assertEqual(stats["total_points"], len(route_points))
        self.assertGreater(stats["total_distance"], 0)
        self.assertGreater(stats["num_rows"], 0)
        self.assertGreaterEqual(stats["num_turn_points"], 0)
        self.assertGreater(stats["estimated_area"], 0)
    
    def test_route_validation(self):
        """测试路线验证"""
        # 生成正常路线
        route_points = self.generator.generate_route()
        issues = self.generator.validate_route()
        
        # 对于正常参数，应该没有严重问题
        self.assertIsInstance(issues, list)
        
        # 测试无效参数
        invalid_config = NRouteConfig(
            plot_length=0.0,  # 无效长度
            point_spacing=100.0  # 过大点距
        )
        
        invalid_generator = NRouteGenerator(invalid_config)
        invalid_generator.generate_route()
        invalid_issues = invalid_generator.validate_route()
        
        # 应该有一些问题
        self.assertGreater(len(invalid_issues), 0)
    
    def test_distance_calculation(self):
        """测试距离计算"""
        # 创建两个已知距离的点
        lat1, lon1 = 39.9042, 116.4074
        lat2, lon2 = 39.9042, 116.4074 + 0.001  # 向东约85米
        
        distance = self.generator._calculate_gps_distance(lat1, lon1, lat2, lon2)
        
        # 距离应该约为85米
        self.assertGreater(distance, 80)
        self.assertLess(distance, 95)
    
    def test_convenience_functions(self):
        """测试便利函数"""
        # 测试create_n_route_generator
        generator = create_n_route_generator(
            start_latitude=39.9042,
            start_longitude=116.4074,
            plot_length=100.0,
            plot_width=50.0,
            row_spacing=2.0,
            direction=RouteDirection.NORTH_SOUTH
        )
        
        self.assertIsInstance(generator, NRouteGenerator)
        
        # 测试generate_simple_n_route
        route_points = generate_simple_n_route(
            start_latitude=39.9042,
            start_longitude=116.4074,
            length=100.0,
            width=50.0,
            spacing=2.0
        )
        
        self.assertIsInstance(route_points, list)
        self.assertGreater(len(route_points), 0)


class TestCSVImporter(BaseTestCase):
    """CSV导入器测试"""
    
    def setUp(self):
        super().setUp()
        self.temp_dir = tempfile.mkdtemp()
        self.temp_file = os.path.join(self.temp_dir, "test_plots.csv")
    
    def tearDown(self):
        """清理临时文件"""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def create_test_csv_file(self, data: List[Dict[str, str]]):
        """创建测试CSV文件"""
        with open(self.temp_file, 'w', newline='', encoding='utf-8') as csvfile:
            if data:
                fieldnames = data[0].keys()
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(data)
    
    def test_import_config_creation(self):
        """测试导入配置创建"""
        config = ImportConfig(
            file_path=self.temp_file,
            format_type=CSVFormat.STANDARD_PLOTS,
            import_mode=ImportMode.PLOTS_ONLY
        )
        
        self.assertEqual(config.file_path, self.temp_file)
        self.assertEqual(config.format_type, CSVFormat.STANDARD_PLOTS)
        self.assertEqual(config.import_mode, ImportMode.PLOTS_ONLY)
        self.assertIsNotNone(config.column_mapping)
    
    def test_standard_plots_import(self):
        """测试标准小区格式导入"""
        # 创建测试数据
        test_data = [
            {
                "plot_id": "1",
                "start_x": "0.0",
                "start_y": "0.0",
                "length": "5.0",
                "interval": "1.0",
                "density": "25",
                "seed_type": "type_a"
            },
            {
                "plot_id": "2",
                "start_x": "6.0",
                "start_y": "0.0",
                "length": "5.0",
                "interval": "1.0",
                "density": "30",
                "seed_type": "type_b"
            }
        ]
        
        self.create_test_csv_file(test_data)
        
        # 创建导入器并导入
        config = ImportConfig(
            file_path=self.temp_file,
            format_type=CSVFormat.STANDARD_PLOTS
        )
        importer = CSVImporter(config)
        result = importer.import_data()
        
        # 检查结果
        self.assertTrue(result["success"])
        self.assertIn("data", result)
        self.assertIn("stats", result)
        
        plots = result["data"]["plots"]
        self.assertEqual(len(plots), 2)
        
        # 检查第一个小区
        plot1 = plots[0]
        self.assertEqual(plot1.plot_id, 1)
        self.assertAlmostEqual(plot1.start_x, 0.0, places=2)
        self.assertAlmostEqual(plot1.start_y, 0.0, places=2)
        self.assertAlmostEqual(plot1.length, 5.0, places=2)
        self.assertEqual(plot1.density, 25)
        self.assertEqual(plot1.seed_type, "type_a")
        
        # 检查统计信息
        stats = result["stats"]
        self.assertEqual(stats["total_rows"], 2)
        self.assertEqual(stats["valid_rows"], 2)
        self.assertEqual(stats["invalid_rows"], 0)
        self.assertEqual(stats["imported_plots"], 2)
    
    def test_gps_coordinates_import(self):
        """测试GPS坐标格式导入"""
        # 创建测试数据
        test_data = [
            {
                "plot_id": "1",
                "latitude": "39.9042",
                "longitude": "116.4074",
                "length": "5.0",
                "width": "2.0",
                "density": "25",
                "seed_type": "type_a"
            },
            {
                "plot_id": "2",
                "latitude": "39.9042",
                "longitude": "116.4075",
                "length": "5.0",
                "width": "2.0",
                "density": "30",
                "seed_type": "type_b"
            }
        ]
        
        self.create_test_csv_file(test_data)
        
        # 创建导入器并导入
        config = ImportConfig(
            file_path=self.temp_file,
            format_type=CSVFormat.GPS_COORDINATES,
            coordinate_origin=(39.9042, 116.4074)
        )
        importer = CSVImporter(config)
        result = importer.import_data()
        
        # 检查结果
        self.assertTrue(result["success"])
        plots = result["data"]["plots"]
        self.assertEqual(len(plots), 2)
        
        # 检查第一个小区（原点）
        plot1 = plots[0]
        self.assertEqual(plot1.plot_id, 1)
        self.assertAlmostEqual(plot1.start_x, 0.0, places=2)  # 原点X
        self.assertAlmostEqual(plot1.start_y, 0.0, places=2)  # 原点Y
        
        # 检查第二个小区
        plot2 = plots[1]
        self.assertEqual(plot2.plot_id, 2)
        self.assertGreater(plot2.start_x, 0.0)  # 应该有X偏移
    
    def test_invalid_data_handling(self):
        """测试无效数据处理"""
        # 创建包含无效数据的测试文件
        test_data = [
            {
                "plot_id": "1",
                "start_x": "0.0",
                "start_y": "0.0",
                "length": "5.0",
                "interval": "1.0",
                "density": "25",
                "seed_type": "type_a"
            },
            {
                "plot_id": "invalid",  # 无效的ID
                "start_x": "not_a_number",  # 无效的X坐标
                "start_y": "0.0",
                "length": "5.0",
                "interval": "1.0",
                "density": "25",
                "seed_type": "type_b"
            },
            {
                "plot_id": "3",
                "start_x": "12.0",
                "start_y": "0.0",
                "length": "-5.0",  # 负长度
                "interval": "1.0",
                "density": "0",  # 零密度
                "seed_type": "type_c"
            }
        ]
        
        self.create_test_csv_file(test_data)
        
        # 创建导入器
        config = ImportConfig(
            file_path=self.temp_file,
            format_type=CSVFormat.STANDARD_PLOTS,
            validate_data=True,
            skip_invalid_rows=True
        )
        importer = CSVImporter(config)
        result = importer.import_data()
        
        # 检查结果
        self.assertTrue(result["success"])
        plots = result["data"]["plots"]
        
        # 应该有1个有效的小区（跳过无效的）
        self.assertEqual(len(plots), 1)
        self.assertEqual(plots[0].plot_id, 1)
        
        # 检查统计信息
        stats = result["stats"]
        self.assertEqual(stats["total_rows"], 3)
        self.assertEqual(stats["valid_rows"], 1)
        self.assertEqual(stats["invalid_rows"], 2)
        self.assertGreater(len(stats["errors"]), 0)
    
    def test_file_not_found(self):
        """测试文件不存在的情况"""
        config = ImportConfig(file_path="/nonexistent/file.csv")
        importer = CSVImporter(config)
        result = importer.import_data()
        
        # 应该失败
        self.assertFalse(result["success"])
        self.assertIn("error", result)
        self.assertIn("不存在", result["error"])
    
    def test_convenience_functions(self):
        """测试便利函数"""
        # 创建测试文件
        test_data = [
            {
                "plot_id": "1",
                "start_x": "0.0",
                "start_y": "0.0",
                "length": "5.0",
                "interval": "1.0",
                "density": "25",
                "seed_type": "type_a"
            }
        ]
        self.create_test_csv_file(test_data)
        
        # 测试import_csv_plots
        plots, stats = import_csv_plots(self.temp_file)
        
        self.assertEqual(len(plots), 1)
        self.assertEqual(plots[0].plot_id, 1)
        self.assertEqual(stats["total_rows"], 1)
        
        # 测试import_gps_coordinates（使用相同文件）
        plots2, stats2 = import_gps_coordinates(self.temp_file)
        
        self.assertEqual(len(plots2), 1)
        self.assertEqual(plots2[0].plot_id, 1)
    
    def test_create_seed_plan_from_import(self):
        """测试从导入数据创建播种计划"""
        # 创建测试文件
        test_data = [
            {
                "plot_id": "1",
                "start_x": "0.0",
                "start_y": "0.0",
                "length": "5.0",
                "interval": "1.0",
                "density": "25",
                "seed_type": "type_a"
            }
        ]
        self.create_test_csv_file(test_data)
        
        # 导入数据
        config = ImportConfig(file_path=self.temp_file)
        importer = CSVImporter(config)
        result = importer.import_data()
        
        self.assertTrue(result["success"])
        
        # 创建播种计划
        seed_plan = importer.create_seed_plan_from_import(result["data"])
        
        self.assertIsInstance(seed_plan, SeedPlan)
        self.assertEqual(len(seed_plan.plots), 1)
        self.assertEqual(seed_plan.plots[0].plot_id, 1)


class TestRoutePoint(BaseTestCase):
    """路线点测试"""
    
    def test_route_point_creation(self):
        """测试路线点创建"""
        route_point = RoutePoint(
            latitude=39.9042,
            longitude=116.4074,
            altitude=50.0,
            heading=90.0,
            row_index=0,
            point_index=5,
            is_turn_point=True,
            turn_direction=TurnDirection.RIGHT
        )
        
        self.assertEqual(route_point.latitude, 39.9042)
        self.assertEqual(route_point.longitude, 116.4074)
        self.assertEqual(route_point.altitude, 50.0)
        self.assertEqual(route_point.heading, 90.0)
        self.assertEqual(route_point.row_index, 0)
        self.assertEqual(route_point.point_index, 5)
        self.assertTrue(route_point.is_turn_point)
        self.assertEqual(route_point.turn_direction, TurnDirection.RIGHT)
        self.assertIsNotNone(route_point.timestamp)
    
    def test_timestamp_auto_generation(self):
        """测试时间戳自动生成"""
        route_point = RoutePoint(latitude=39.9042, longitude=116.4074)
        
        self.assertIsNotNone(route_point.timestamp)
        self.assertIsInstance(route_point.timestamp, float)


if __name__ == '__main__':
    unittest.main()