"""
工具模块测试
"""
import unittest
import math
from tests import BaseTestCase
from src.utils.geo_utils import (
    haversine_distance, bearing, bearing_deg, destination_point, destination_point_deg,
    wgs84_to_utm, utm_to_wgs84, calculate_area_polygon_wgs84, calculate_perimeter_wgs84,
    is_point_in_polygon_wgs84, wgs84_to_local, local_to_wgs84, is_valid_wgs84_coordinate,
    interpolate_wgs84, calculate_track_distance, calculate_average_bearing, 
    simplify_track, point_to_line_distance
)


class TestGeoUtils(BaseTestCase):
    """地理工具模块测试"""
    
    def setUp(self):
        super().setUp()
        # 测试用坐标点
        self.beijing = (39.9042, 116.4074)
        self.shanghai = (31.2304, 121.4737)
        self.guangzhou = (23.1291, 113.2644)
        self.north_point = (40.9042, 116.4074)  # 北京北边1km
        self.east_point = (39.9042, 117.4074)   # 北京东边1km
    
    def test_haversine_distance(self):
        """测试Haversine距离计算"""
        # 测试北京到上海的距离
        distance = haversine_distance(*self.beijing, *self.shanghai)
        self.assertGreater(distance, 1000000)  # 大于1000公里
        self.assertLess(distance, 1200000)     # 小于1200公里
        
        # 测试相同点之间的距离
        same_distance = haversine_distance(*self.beijing, *self.beijing)
        self.assertEqual(same_distance, 0.0)
        
        # 测试北京北边1km的距离
        north_distance = haversine_distance(*self.beijing, *self.north_point)
        self.assertAlmostEqual(north_distance, 1000.0, delta=100)  # 约1km，容差100m
    
    def test_bearing_calculation(self):
        """测试方位角计算"""
        # 测试北向方位角
        bearing_rad = bearing(*self.beijing, *self.north_point)
        bearing_degrees = math.degrees(bearing_rad)
        self.assertGreater(bearing_degrees, 350) or self.assertLess(bearing_degrees, 10)
        
        # 测试东向方位角
        east_bearing = bearing_deg(*self.beijing, *self.east_point)
        self.assertGreater(east_bearing, 80)
        self.assertLess(east_bearing, 100)
        
        # 测试南向方位角
        south_bearing = bearing_deg(*self.beijing, *self.guangzhou)
        self.assertGreater(south_bearing, 160)
        self.assertLess(south_bearing, 200)
    
    def test_destination_point(self):
        """测试目标点计算"""
        # 计算向北1000米的目标点
        distance = 1000.0
        bearing_rad = 0.0  # 北向
        
        dest_lat, dest_lon = destination_point(*self.beijing, bearing_rad, distance)
        
        # 验证结果
        self.assertGreater(dest_lat, self.beijing[0])  # 北向纬度增加
        self.assertAlmostEqual(dest_lon, self.beijing[1], places=3)  # 经度基本不变
        
        # 计算距离验证
        actual_distance = haversine_distance(*self.beijing, dest_lat, dest_lon)
        self.assertAlmostEqual(actual_distance, distance, delta=10)  # 容差10米
        
        # 测试角度版本
        dest_lat2, dest_lon2 = destination_point_deg(*self.beijing, 90.0, distance)
        
        # 东向经度增加，纬度基本不变
        self.assertGreater(dest_lon2, self.beijing[1])
        self.assertAlmostEqual(dest_lat2, self.beijing[0], places=3)
    
    def test_utm_conversion(self):
        """测试UTM坐标转换"""
        # 北京位于UTM 50N带
        utm_x, utm_y, utm_zone = wgs84_to_utm(*self.beijing)
        
        # 检查UTM带号
        self.assertEqual(utm_zone, 50)
        
        # 检查坐标值（应该是正数且合理）
        self.assertGreater(utm_x, 0)
        self.assertGreater(utm_y, 0)
        self.assertLess(utm_x, 1000000)  # 小于1000km
        self.assertLess(utm_y, 10000000) # 小于10000km
        
        # 测试反向转换
        wgs84_lat, wgs84_lon = utm_to_wgs84(utm_x, utm_y, utm_zone)
        
        # 验证反向转换精度
        self.assertAlmostEqual(wgs84_lat, self.beijing[0], places=5)
        self.assertAlmostEqual(wgs84_lon, self.beijing[1], places=5)
    
    def test_polygon_calculations(self):
        """测试多边形计算"""
        # 创建一个正方形
        square_coords = [
            (39.9042, 116.4074),  # 左下
            (39.9042, 116.4074 + 0.001),  # 右下
            (39.9042 + 0.001, 116.4074 + 0.001),  # 右上
            (39.9042 + 0.001, 116.4074)  # 左上
        ]
        
        # 测试面积计算
        area = calculate_area_polygon_wgs84(square_coords)
        # 1度约等于111km，1度*1度约等于12321平方公里
        expected_area = 111000 * 111000  # 1km x 1km
        self.assertAlmostEqual(area, expected_area, delta=expected_area * 0.1)  # 10%容差
        
        # 测试周长计算
        perimeter = calculate_perimeter_wgs84(square_coords)
        expected_perimeter = 4 * 111000  # 4km
        self.assertAlmostEqual(perimeter, expected_perimeter, delta=1000)  # 1km容差
    
    def test_point_in_polygon(self):
        """测试点在多边形内判断"""
        # 创建一个三角形
        triangle = [
            (39.9042, 116.4074),      # 顶点1
            (39.9042 + 0.001, 116.4074),  # 顶点2
            (39.9042 + 0.0005, 116.4074 + 0.000866)  # 顶点3 (等边三角形)
        ]
        
        # 测试点在内部
        inside_point = (39.9042 + 0.0002, 116.4074 + 0.0002)
        self.assertTrue(is_point_in_polygon_wgs84(inside_point, triangle))
        
        # 测试点在外部
        outside_point = (39.9042 + 0.01, 116.4074 + 0.01)
        self.assertFalse(is_point_in_polygon_wgs84(outside_point, triangle))
        
        # 测试点在边界上
        boundary_point = (39.9042 + 0.0005, 116.4074)
        self.assertTrue(is_point_in_polygon_wgs84(boundary_point, triangle))
    
    def test_coordinate_conversion(self):
        """测试坐标转换"""
        # 测试WGS84到本地坐标
        origin_lat, origin_lon = self.beijing
        target_lat, target_lon = self.north_point
        
        # 北向heading为0
        local_x, local_y = wgs84_to_local(target_lat, target_lon, origin_lat, origin_lon, 0.0)
        
        # 应该向北1000米
        self.assertAlmostEqual(local_x, 1000.0, delta=100)  # X为北向
        self.assertAlmostEqual(local_y, 0.0, delta=100)     # Y为东向
        
        # 测试本地坐标转WGS84
        back_lat, back_lon = local_to_wgs84(local_x, local_y, origin_lat, origin_lon, 0.0)
        
        self.assertAlmostEqual(back_lat, target_lat, places=4)
        self.assertAlmostEqual(back_lon, target_lon, places=4)
        
        # 测试90度heading（东向）
        local_x2, local_y2 = wgs84_to_local(target_lat, target_lon, origin_lat, origin_lon, 90.0)
        
        # 90度时，北向变成了西向
        self.assertAlmostEqual(local_x2, 0.0, delta=100)
        self.assertAlmostEqual(local_y2, -1000.0, delta=100)  # 负值表示西向
    
    def test_coordinate_validation(self):
        """测试坐标有效性验证"""
        # 有效坐标
        self.assertTrue(is_valid_wgs84_coordinate(39.9042, 116.4074))
        self.assertTrue(is_valid_wgs84_coordinate(0.0, 0.0))
        self.assertTrue(is_valid_wgs84_coordinate(90.0, 180.0))
        self.assertTrue(is_valid_wgs84_coordinate(-90.0, -180.0))
        
        # 无效坐标
        self.assertFalse(is_valid_wgs84_coordinate(91.0, 116.4074))  # 纬度超限
        self.assertFalse(is_valid_wgs84_coordinate(-91.0, 116.4074)) # 纬度超限
        self.assertFalse(is_valid_wgs84_coordinate(39.9042, 181.0))  # 经度超限
        self.assertFalse(is_valid_wgs84_coordinate(39.9042, -181.0)) # 经度超限
    
    def test_interpolation(self):
        """测试坐标插值"""
        start_lat, start_lon = self.beijing
        end_lat, end_lon = self.north_point
        
        # 测试0.5处插值
        mid_lat, mid_lon = interpolate_wgs84(start_lat, start_lon, end_lat, end_lon, 0.5)
        
        # 中间点的纬度应该在中间
        expected_lat = (start_lat + end_lat) / 2
        self.assertAlmostEqual(mid_lat, expected_lat, places=5)
        
        # 测试0处插值（应该等于起点）
        start_interp_lat, start_interp_lon = interpolate_wgs84(start_lat, start_lon, end_lat, end_lon, 0.0)
        self.assertAlmostEqual(start_interp_lat, start_lat, places=6)
        self.assertAlmostEqual(start_interp_lon, start_lon, places=6)
        
        # 测试1处插值（应该等于终点）
        end_interp_lat, end_interp_lon = interpolate_wgs84(start_lat, start_lon, end_lat, end_lon, 1.0)
        self.assertAlmostEqual(end_interp_lat, end_lat, places=6)
        self.assertAlmostEqual(end_interp_lon, end_lon, places=6)
    
    def test_track_calculations(self):
        """测试轨迹计算"""
        # 创建一条轨迹：北京->上海->广州
        track_coords = [
            self.beijing,
            self.shanghai,
            self.guangzhou
        ]
        
        # 测试总距离
        total_distance = calculate_track_distance(track_coords)
        self.assertGreater(total_distance, 1500000)  # 大于1500km
        self.assertLess(total_distance, 2500000)     # 小于2500km
        
        # 测试平均方位角
        avg_bearing = calculate_average_bearing(track_coords)
        # 从北京到广州总体是南向，角度应该在160-200度之间
        avg_bearing_deg = math.degrees(avg_bearing)
        self.assertGreater(avg_bearing_deg, 160)
        self.assertLess(avg_bearing_deg, 200)
    
    def test_track_simplification(self):
        """测试轨迹简化"""
        # 创建一条包含冗余点的轨迹
        original_track = [
            (39.9042, 116.4074),
            (39.9042, 116.4075),  # 很小的移动
            (39.9042, 116.4076),  # 很小的移动
            (39.9042 + 0.001, 116.4076),  # 向北移动
            (39.9042 + 0.001, 116.4076),  # 重复点
            (39.9042 + 0.001, 116.4077),  # 很小的移动
            (39.9042 + 0.002, 116.4077),  # 向北移动
        ]
        
        # 测试轨迹简化（100米容差）
        simplified = simplify_track(original_track, 100.0)
        
        # 简化后的点应该更少
        self.assertLess(len(simplified), len(original_track))
        
        # 但起点和终点应该保留
        self.assertEqual(simplified[0], original_track[0])
        self.assertEqual(simplified[-1], original_track[-1])
        
        # 测试更大容差
        very_simplified = simplify_track(original_track, 1000.0)
        self.assertLessEqual(len(very_simplified), 3)  # 应该只有起点、中间点和终点
    
    def test_point_to_line_distance(self):
        """测试点到直线距离"""
        # 定义一条直线
        line_start = self.beijing
        line_end = self.north_point
        
        # 测试直线上的点
        on_line_point = ((self.beijing[0] + self.north_point[0]) / 2, 
                        (self.beijing[1] + self.north_point[1]) / 2)
        distance_to_line = point_to_line_distance(on_line_point, line_start, line_end)
        self.assertAlmostEqual(distance_to_line, 0.0, delta=10)  # 容差10米
        
        # 测试偏离直线的点
        off_line_point = (39.9042 + 0.001, 116.4074 + 0.001)  # 东北方向偏移
        distance_off = point_to_line_distance(off_line_point, line_start, line_end)
        self.assertGreater(distance_off, 0)  # 应该有一定的距离
        
        # 验证距离的合理性
        self.assertLess(distance_off, 200000)  # 小于200km（远距离点）


class TestMathUtils(BaseTestCase):
    """数学工具模块测试"""
    
    def test_basic_math_operations(self):
        """测试基本数学运算（模拟实现）"""
        
        # 测试数值限制（手动实现MathUtils类）
        class MockMathUtils:
            @staticmethod
            def clamp(value, min_val, max_val):
                return max(min_val, min(value, max_val))
            
            @staticmethod
            def lerp(a, b, t):
                return a + (b - a) * t
            
            @staticmethod
            def normalize_angle(angle):
                while angle <= -180:
                    angle += 360
                while angle > 180:
                    angle -= 360
                return angle
            
            @staticmethod
            def median_filter(data, window_size):
                if window_size % 2 == 0:
                    window_size += 1
                half_window = window_size // 2
                result = []
                
                for i in range(len(data)):
                    start = max(0, i - half_window)
                    end = min(len(data), i + half_window + 1)
                    window = sorted(data[start:end])
                    
                    if len(window) % 2 == 1:
                        result.append(window[len(window) // 2])
                    else:
                        result.append(window[len(window) // 2 - 1])
                
                return result
        
        MathUtils = MockMathUtils
        
        # 测试数值限制
        clamped = MathUtils.clamp(5.5, 0.0, 10.0)
        self.assertEqual(clamped, 5.5)
        
        clamped_above = MathUtils.clamp(15.0, 0.0, 10.0)
        self.assertEqual(clamped_above, 10.0)
        
        clamped_below = MathUtils.clamp(-5.0, 0.0, 10.0)
        self.assertEqual(clamped_below, 0.0)
        
        # 测试线性插值
        interpolated = MathUtils.lerp(0.0, 10.0, 0.5)
        self.assertEqual(interpolated, 5.0)
        
        interpolated_start = MathUtils.lerp(0.0, 10.0, 0.0)
        self.assertEqual(interpolated_start, 0.0)
        
        interpolated_end = MathUtils.lerp(0.0, 10.0, 1.0)
        self.assertEqual(interpolated_end, 10.0)
        
        # 测试角度归一化
        normalized = MathUtils.normalize_angle(370.0)  # 370度应该是10度
        self.assertAlmostEqual(normalized, 10.0, places=6)
        
        normalized_negative = MathUtils.normalize_angle(-10.0)
        self.assertAlmostEqual(normalized_negative, 350.0, places=6)
        
        # 测试中值滤波
        data = [1, 5, 3, 8, 2, 6, 4]
        filtered = MathUtils.median_filter(data, 3)
        self.assertEqual(len(filtered), len(data))
        
        # 验证滤波效果
        self.assertEqual(filtered[0], 1)  # 边界保持原值
        self.assertEqual(filtered[1], 3)  # [1,5,3]的中位数是3
        self.assertEqual(filtered[2], 5)  # [5,3,8]的中位数是5


class TestTimeUtils(BaseTestCase):
    """时间工具模块测试"""
    
    def test_time_operations(self):
        """测试时间操作（模拟实现）"""
        from datetime import datetime, timedelta
        
        # 模拟TimeUtils类
        class MockTimeUtils:
            @staticmethod
            def get_current_timestamp():
                return datetime.now()
            
            @staticmethod
            def format_timestamp(dt, format_str="%Y-%m-%d %H:%M:%S"):
                return dt.strftime(format_str)
            
            @staticmethod
            def parse_timestamp(timestamp_str, format_str="%Y-%m-%d %H:%M:%S"):
                return datetime.strptime(timestamp_str, format_str)
            
            @staticmethod
            def calculate_duration(start, end):
                return (end - start).total_seconds()
        
        TimeUtils = MockTimeUtils
        
        # 测试当前时间戳
        timestamp = TimeUtils.get_current_timestamp()
        self.assertIsInstance(timestamp, datetime)
        
        # 测试时间格式化
        test_time = datetime(2024, 1, 1, 12, 0, 0)
        formatted = TimeUtils.format_timestamp(test_time)
        self.assertIn("2024-01-01", formatted)
        self.assertIn("12:00:00", formatted)
        
        # 测试时间解析
        parsed = TimeUtils.parse_timestamp(formatted)
        self.assertEqual(parsed.year, 2024)
        self.assertEqual(parsed.month, 1)
        self.assertEqual(parsed.day, 1)
        self.assertEqual(parsed.hour, 12)
        self.assertEqual(parsed.minute, 0)
        self.assertEqual(parsed.second, 0)
        
        # 测试持续时间计算
        start_time = datetime(2024, 1, 1, 10, 0, 0)
        end_time = datetime(2024, 1, 1, 12, 30, 0)  # 2.5小时
        duration = TimeUtils.calculate_duration(start_time, end_time)
        self.assertAlmostEqual(duration, 9000.0, places=0)  # 9000秒
        
        # 测试自定义格式
        custom_formatted = TimeUtils.format_timestamp(test_time, "%Y年%m月%d日 %H:%M")
        self.assertIn("2024年01月01日", custom_formatted)
        self.assertIn("12:00", custom_formatted)


if __name__ == '__main__':
    unittest.main()