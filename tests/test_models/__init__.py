"""
数据模型模块测试
"""
import unittest
from datetime import datetime, timedelta
from tests import BaseTestCase, MockDataGenerator
from src.models.gps_data import GPSData, GPSQuality, RTKStatus
from src.models.encoder_data import EncoderData, EncoderDirection
from src.models.plot import Plot, PlotStatus
from src.models.fused_state import FusedState


class TestGPSData(BaseTestCase):
    """GPS数据模型测试"""
    
    def setUp(self):
        super().setUp()
        self.gps_data = MockDataGenerator.create_gps_data()
    
    def test_gps_data_creation(self):
        """测试GPS数据创建"""
        gps_data = GPSData.create_valid_gps(
            latitude=39.9042, 
            longitude=116.4074,
            altitude=50.0,
            speed=2.5,
            heading=90.0
        )
        
        self.assertEqual(gps_data.latitude, 39.9042)
        self.assertEqual(gps_data.longitude, 116.4074)
        self.assertEqual(gps_data.altitude, 50.0)
        self.assertEqual(gps_data.speed, 2.5)
        self.assertEqual(gps_data.heading, 90.0)
        self.assertIsInstance(gps_data.timestamp, datetime)
    
    def test_gps_validity_checks(self):
        """测试GPS有效性检查"""
        # 测试有效GPS数据
        valid_gps = GPSData.create_valid_gps(39.9042, 116.4074)
        self.assertTrue(valid_gps.is_valid)
        self.assertFalse(valid_gps.is_rtk_fixed)
        
        # 测试无效GPS数据
        invalid_gps = GPSData(
            timestamp=datetime.now(),
            latitude=39.9042,
            longitude=116.4074,
            quality=GPSQuality.INVALID
        )
        self.assertFalse(invalid_gps.is_valid)
        
        # 测试RTK固定解
        rtk_fixed_gps = GPSData(
            timestamp=datetime.now(),
            latitude=39.9042,
            longitude=116.4074,
            rtk_status=RTKStatus.FIXED
        )
        self.assertTrue(rtk_fixed_gps.is_rtk_fixed)
        self.assertTrue(rtk_fixed_gps.has_rtk_solution)
    
    def test_gps_accuracy_calculation(self):
        """测试GPS精度计算"""
        gps_data = GPSData(
            timestamp=datetime.now(),
            latitude=39.9042,
            longitude=116.4074,
            hdop=1.5,
            vdop=2.0
        )
        
        # 测试水平精度
        expected_horizontal = 1.5 * 5.0  # 7.5米
        self.assertAlmostEqual(gps_data.accuracy_horizontal, expected_horizontal, places=2)
        
        # 测试垂直精度
        expected_vertical = 2.0 * 10.0  # 20米
        self.assertAlmostEqual(gps_data.accuracy_vertical, expected_vertical, places=2)
    
    def test_gps_distance_calculation(self):
        """测试GPS距离计算"""
        gps1 = GPSData.create_valid_gps(39.9042, 116.4074)  # 北京
        gps2 = GPSData.create_valid_gps(31.2304, 121.4737)  # 上海
        
        # 简化的距离计算(适用于小范围)
        distance = gps1.distance_to(gps2)
        self.assertGreater(distance, 1000000)  # 大于1000公里
        self.assertLess(distance, 1200000)     # 小于1200公里
        
        # 测试近距离点
        gps3 = GPSData.create_valid_gps(39.9042, 116.4074)  # 北京
        gps4 = GPSData.create_valid_gps(39.9142, 116.4074)  # 北边1公里
        distance_near = gps3.distance_to(gps4)
        self.assertGreater(distance_near, 1000)   # 大于1000米
        self.assertLess(distance_near, 1200)    # 小于1200米
    
    def test_gps_bearing_calculation(self):
        """测试GPS方位角计算"""
        gps1 = GPSData.create_valid_gps(39.9042, 116.4074)
        gps2 = GPSData.create_valid_gps(39.9142, 116.4074)  # 北边1km
        
        bearing = gps1.bearing_to(gps2)
        self.assertGreaterEqual(bearing, 0)  # 使用greaterEqual以处理0度情况
        self.assertLessEqual(bearing, 360)
        
        # 北边应该是接近0度或360度
        self.assertTrue(bearing < 30 or bearing > 330 or bearing == 0.0)
        
        # 测试向东的方位角
        gps3 = GPSData.create_valid_gps(39.9042, 116.4074)
        gps4 = GPSData.create_valid_gps(39.9042, 116.4174)  # 东边1km
        bearing_east = gps3.bearing_to(gps4)
        self.assertGreater(bearing_east, 70)   # 应该在90度附近
        self.assertLess(bearing_east, 110)    # 应该在90度附近
    
    def test_gps_serialization(self):
        """测试GPS数据序列化"""
        original = GPSData.create_valid_gps(39.9042, 116.4074, altitude=100.0)
        
        # 转换为字典
        data_dict = original.to_dict()
        self.assertIn("latitude", data_dict)
        self.assertIn("longitude", data_dict)
        self.assertIn("altitude", data_dict)
        self.assertIn("timestamp", data_dict)
        
        # 从字典创建
        restored = GPSData.from_dict(data_dict)
        self.assertEqual(restored.latitude, original.latitude)
        self.assertEqual(restored.longitude, original.longitude)
        self.assertEqual(restored.altitude, original.altitude)


class TestEncoderData(BaseTestCase):
    """编码器数据模型测试"""
    
    def setUp(self):
        super().setUp()
        self.encoder_data = MockDataGenerator.create_encoder_data()
    
    def test_encoder_data_creation(self):
        """测试编码器数据创建"""
        encoder_data = EncoderData.create_encoder_data(
            pulse_count=1000,
            delta_pulse=10,
            speed=2.0,
            direction=EncoderDirection.FORWARD
        )
        
        self.assertEqual(encoder_data.pulse_count, 1000)
        self.assertEqual(encoder_data.delta_pulse, 10)
        self.assertEqual(encoder_data.speed, 2.0)
        self.assertEqual(encoder_data.direction, EncoderDirection.FORWARD)
    
    def test_wheel_calculations(self):
        """测试轮子相关计算"""
        encoder_data = EncoderData(
            timestamp=datetime.now(),
            pulse_count=1000,
            delta_pulse=10,
            pulses_per_revolution=40000,
            wheel_diameter=0.5
        )
        
        # 测试轮周长
        expected_circumference = 3.14159 * 0.5  # π * d
        self.assertAlmostEqual(encoder_data.wheel_circumference, expected_circumference, places=2)
        
        # 测试总位移
        expected_displacement = (1000 / 40000) * encoder_data.wheel_circumference
        self.assertAlmostEqual(encoder_data.displacement, expected_displacement, places=4)
        
        # 测试增量位移
        expected_delta_displacement = (10 / 40000) * encoder_data.wheel_circumference
        self.assertAlmostEqual(encoder_data.delta_displacement, expected_delta_displacement, places=4)
    
    def test_direction_detection(self):
        """测试方向自动检测"""
        # 正向脉冲
        forward_encoder = EncoderData(
            timestamp=datetime.now(),
            pulse_count=1000,
            delta_pulse=10,
            direction=EncoderDirection.UNKNOWN
        )
        self.assertEqual(forward_encoder.direction, EncoderDirection.FORWARD)
        
        # 反向脉冲
        backward_encoder = EncoderData(
            timestamp=datetime.now(),
            pulse_count=1000,
            delta_pulse=-5,
            direction=EncoderDirection.UNKNOWN
        )
        self.assertEqual(backward_encoder.direction, EncoderDirection.BACKWARD)
        
        # 零脉冲
        stationary_encoder = EncoderData(
            timestamp=datetime.now(),
            pulse_count=1000,
            delta_pulse=0,
            direction=EncoderDirection.UNKNOWN
        )
        self.assertEqual(stationary_encoder.direction, EncoderDirection.UNKNOWN)
    
    def test_speed_calculation(self):
        """测试速度计算"""
        prev_time = datetime.now() - timedelta(seconds=2)
        
        prev_encoder = EncoderData(
            timestamp=prev_time,
            pulse_count=500,
            delta_pulse=0,
            wheel_diameter=0.5,
            pulses_per_revolution=40000
        )
        
        current_encoder = EncoderData(
            timestamp=datetime.now(),
            pulse_count=1000,
            delta_pulse=500,
            wheel_diameter=0.5,
            pulses_per_revolution=40000
        )
        
        calculated_speed = current_encoder.calculate_speed(prev_encoder)
        
        # 验证速度计算
        self.assertGreater(calculated_speed, 0)
        self.assertLess(calculated_speed, 10)  # 合理的速度范围
    
    def test_movement_detection(self):
        """测试移动状态检测"""
        moving_encoder = EncoderData(
            timestamp=datetime.now(),
            pulse_count=1000,
            delta_pulse=10,
            speed=2.0
        )
        self.assertTrue(moving_encoder.is_moving())
        
        stationary_encoder = EncoderData(
            timestamp=datetime.now(),
            pulse_count=1000,
            delta_pulse=0,
            speed=0.005
        )
        self.assertFalse(stationary_encoder.is_moving())


class TestPlot(BaseTestCase):
    """小区数据模型测试"""
    
    def test_plot_creation(self):
        """测试小区数据创建"""
        plot = Plot(
            plot_id=1,
            start_x=0.0,
            start_y=0.0,
            length=5.0,
            interval=1.0,
            density=25,
            seed_type="type_a"
        )
        
        self.assertEqual(plot.plot_id, 1)
        self.assertEqual(plot.start_x, 0.0)
        self.assertEqual(plot.start_y, 0.0)
        self.assertEqual(plot.length, 5.0)
        self.assertEqual(plot.interval, 1.0)
        self.assertEqual(plot.density, 25)
        self.assertEqual(plot.seed_type, "type_a")
    
    def test_plot_coordinates(self):
        """测试小区坐标计算"""
        plot = Plot(
            plot_id=1,
            start_x=10.0,
            start_y=5.0,
            length=5.0,
            interval=1.0,
            density=25,
            seed_type="type_a"
        )
        
        # 测试结束坐标
        self.assertEqual(plot.end_x, 10.0)  # X不变
        self.assertEqual(plot.end_y, 10.0)  # Y + length = 5.0 + 5.0
    
    def test_seeding_calculations(self):
        """测试播种相关计算"""
        plot = Plot(
            plot_id=1,
            start_x=0.0,
            start_y=0.0,
            length=5.0,
            interval=1.0,
            density=25,
            seed_type="type_a"
        )
        
        # 测试总播种粒数
        expected_seeds = int(5.0 * 25)  # 125粒
        self.assertEqual(plot.total_seeds, expected_seeds)
        
        # 测试种子间距
        expected_spacing = 1.0 / 25  # 0.04米 = 4厘米
        self.assertAlmostEqual(plot.seed_spacing, expected_spacing, places=3)
    
    def test_plot_serialization(self):
        """测试小区数据序列化"""
        original = Plot(
            plot_id=1,
            start_x=0.0,
            start_y=0.0,
            length=5.0,
            interval=1.0,
            density=25,
            seed_type="type_a",
            status=PlotStatus.PENDING
        )
        
        # 转换为字典
        data_dict = original.to_dict()
        self.assertIn("plot_id", data_dict)
        self.assertIn("start_x", data_dict)
        self.assertIn("length", data_dict)
        self.assertIn("density", data_dict)
        
        # 从字典创建
        restored = Plot.from_dict(data_dict)
        self.assertEqual(restored.plot_id, original.plot_id)
        self.assertEqual(restored.start_x, original.start_x)
        self.assertEqual(restored.length, original.length)
        self.assertEqual(restored.density, original.density)


class TestFusedState(BaseTestCase):
    """融合状态模型测试"""
    
    def test_fused_state_creation(self):
        """测试融合状态创建"""
        fused_state = FusedState.create_initial_state(
            position=(10.0, 5.0),
            velocity=(2.0, 0.0),
            heading=90.0
        )
        
        self.assertEqual(fused_state.position, (10.0, 5.0))
        self.assertEqual(fused_state.velocity, (2.0, 0.0))
        self.assertEqual(fused_state.heading, 90.0)
        self.assertEqual(fused_state.confidence, 1.0)
        self.assertTrue(fused_state.gnss_available)
        self.assertTrue(fused_state.encoder_available)
    
    def test_speed_calculations(self):
        """测试速度计算"""
        fused_state = FusedState(
            timestamp=datetime.now(),
            position=(0.0, 0.0),
            velocity=(3.0, 4.0),  # 3m/s in x, 4m/s in y
            heading=0.0,
            confidence=0.9
        )
        
        # 测试速度大小
        expected_speed = 5.0  # sqrt(3^2 + 4^2) = 5
        self.assertAlmostEqual(fused_state.speed, expected_speed, places=2)
        
        # 测试速度(km/h)
        expected_speed_kmh = 5.0 * 3.6  # 18 km/h
        self.assertAlmostEqual(fused_state.speed_kmh, expected_speed_kmh, places=2)
    
    def test_uncertainty_calculations(self):
        """测试不确定性计算"""
        fused_state = FusedState(
            timestamp=datetime.now(),
            position=(0.0, 0.0),
            velocity=(1.0, 1.0),
            heading=45.0,
            confidence=0.8,
            position_covariance=[[0.25, 0.05], [0.05, 0.36]],  # var_x=0.25, var_y=0.36
            velocity_covariance=[[0.01, 0.0], [0.0, 0.01]]
        )
        
        # 测试位置不确定性
        expected_position_uncertainty = (0.25 + 0.36) ** 0.5  # sqrt(0.61)
        self.assertAlmostEqual(fused_state.position_uncertainty, expected_position_uncertainty, places=2)
        
        # 测试速度不确定性
        expected_velocity_uncertainty = (0.01 + 0.01) ** 0.5  # sqrt(0.02)
        self.assertAlmostEqual(fused_state.velocity_uncertainty, expected_velocity_uncertainty, places=2)
    
    def test_overall_confidence(self):
        """测试总体置信度"""
        # 正常情况
        normal_state = FusedState(
            timestamp=datetime.now(),
            position=(0.0, 0.0),
            velocity=(1.0, 0.0),
            heading=0.0,
            confidence=0.9,
            gnss_available=True,
            encoder_available=True
        )
        self.assertGreater(normal_state.overall_confidence, 0.8)
        
        # 只有编码器的情况
        encoder_only_state = FusedState(
            timestamp=datetime.now(),
            position=(0.0, 0.0),
            velocity=(1.0, 0.0),
            heading=0.0,
            confidence=0.9,
            gnss_available=False,
            encoder_available=True
        )
        self.assertLess(encoder_only_state.overall_confidence, 0.9)
        
        # 预测模式的情况
        predicting_state = FusedState(
            timestamp=datetime.now(),
            position=(0.0, 0.0),
            velocity=(1.0, 0.0),
            heading=0.0,
            confidence=0.9,
            gnss_available=True,
            encoder_available=True,
            prediction_time_remaining=120.0  # 2分钟后
        )
        self.assertLess(predicting_state.overall_confidence, 0.5)
    
    def test_prediction(self):
        """测试状态预测"""
        fused_state = FusedState(
            timestamp=datetime.now(),
            position=(0.0, 0.0),
            velocity=(2.0, 1.0),  # 2m/s in x, 1m/s in y
            heading=0.0,
            confidence=1.0,
            prediction_time_remaining=30.0
        )
        
        # 预测1秒后的状态
        predicted_state = fused_state.predict(1.0)
        
        # 验证预测结果
        expected_x = 0.0 + 2.0 * 1.0  # x + vx * dt
        expected_y = 0.0 + 1.0 * 1.0  # y + vy * dt
        
        self.assertAlmostEqual(predicted_state.position[0], expected_x, places=2)
        self.assertAlmostEqual(predicted_state.position[1], expected_y, places=2)
        self.assertEqual(predicted_state.velocity, fused_state.velocity)
        self.assertLess(predicted_state.confidence, fused_state.confidence)
        self.assertEqual(predicted_state.prediction_time_remaining, 29.0)
    
    def test_distance_and_angle(self):
        """测试距离和角度计算"""
        state1 = FusedState.create_initial_state(position=(0.0, 0.0))
        state2 = FusedState.create_initial_state(position=(3.0, 4.0))
        
        # 测试距离
        expected_distance = 5.0  # sqrt(3^2 + 4^2)
        self.assertAlmostEqual(state1.distance_to(state2), expected_distance, places=2)
        
        # 测试角度
        angle = state1.angle_to(state2)
        self.assertGreater(angle, 0)
        self.assertLess(angle, 360)


if __name__ == '__main__':
    unittest.main()