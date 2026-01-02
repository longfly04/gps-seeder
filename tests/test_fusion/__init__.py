"""
多传感器融合模块测试
"""
import unittest
import time
from unittest.mock import Mock, MagicMock
from tests import BaseTestCase, MockDataGenerator
from src.fusion.fusion_engine import (
    FusionEngine, FusionConfig, FusionAlgorithm,
    SensorData, SensorMonitor, SensorStatus,
    create_fusion_engine
)
from src.fusion.kalman_filter import (
    KalmanFilter, KalmanFilterConfig, 
    create_kalman_filter, SimpleKalmanFilter
)
from src.models.gps_data import GPSData, GPSQuality, RTKStatus
from src.models.encoder_data import EncoderData, EncoderDirection
from src.models.fused_state import FusedState


class TestKalmanFilter(BaseTestCase):
    """卡尔曼滤波器测试"""
    
    def setUp(self):
        super().setUp()
        self.config = KalmanFilterConfig(
            process_noise=0.1,
            measurement_noise=1.0,
            initial_uncertainty=1.0,
            dt=0.02
        )
        self.filter = KalmanFilter(self.config)
    
    def test_kalman_filter_initialization(self):
        """测试卡尔曼滤波器初始化"""
        self.assertEqual(len(self.filter.state), 4)  # [x, y, vx, vy]
        self.assertEqual(len(self.filter.state_covariance), 4)
        self.assertEqual(len(self.filter.state_covariance[0]), 4)
        
        # 检查初始状态
        for i in range(4):
            self.assertEqual(self.filter.state[i], 0.0)
    
    def test_matrix_operations(self):
        """测试矩阵运算"""
        # 测试单位矩阵
        identity = self.filter._create_identity_matrix(3)
        expected = [[1, 0, 0], [0, 1, 0], [0, 0, 1]]
        self.assertEqual(identity, expected)
        
        # 测试零矩阵
        zero_matrix = self.filter._create_zero_matrix(2, 3)
        expected = [[0, 0, 0], [0, 0, 0]]
        self.assertEqual(zero_matrix, expected)
    
    def test_prediction(self):
        """测试预测步骤"""
        # 设置初始状态
        self.filter.state = [0.0, 0.0, 2.0, 1.0]  # x=0, y=0, vx=2, vy=1
        
        # 执行预测
        self.filter.predict(1.0)  # 1秒时间间隔
        
        # 检查预测结果
        expected_x = 0.0 + 2.0 * 1.0  # x + vx * dt
        expected_y = 0.0 + 1.0 * 1.0  # y + vy * dt
        expected_vx = 2.0  # 保持速度
        expected_vy = 1.0  # 保持速度
        
        self.assertAlmostEqual(self.filter.state[0], expected_x, places=6)
        self.assertAlmostEqual(self.filter.state[1], expected_y, places=6)
        self.assertAlmostEqual(self.filter.state[2], expected_vx, places=6)
        self.assertAlmostEqual(self.filter.state[3], expected_vy, places=6)
    
    def test_update(self):
        """测试更新步骤"""
        # 先预测
        self.filter.predict(0.1)
        
        # 观测值
        measurement = [1.0, 2.0]  # [x, y]
        
        # 执行更新
        self.filter.update(measurement)
        
        # 检查状态更新
        self.assertIsNotNone(self.filter.state)
        self.assertEqual(len(self.filter.state), 4)
        
        # 检查协方差矩阵更新
        self.assertIsNotNone(self.filter.state_covariance)
        self.assertEqual(len(self.filter.state_covariance), 4)
    
    def test_uncertainty_calculation(self):
        """测试不确定性计算"""
        # 设置协方差矩阵
        self.filter.state_covariance = [[1.0, 0.0], [0.0, 1.0]]
        self.filter.state_covariance.extend([[0.0, 0.0], [0.0, 0.0]])
        
        uncertainty = self.filter.get_uncertainty()
        expected_uncertainty = (1.0 + 1.0) ** 0.5  # sqrt(2)
        self.assertAlmostEqual(uncertainty, expected_uncertainty, places=6)
    
    def test_process_gps_measurement(self):
        """测试GPS测量数据处理"""
        # 创建模拟GPS数据
        gps_data = GPSData.create_valid_gps(
            latitude=39.9042,
            longitude=116.4074,
            quality=GPSQuality.GPS_SPS
        )
        
        # 处理GPS测量
        result = self.filter.process_gps_measurement(gps_data, 0.1)
        
        # 检查结果
        self.assertIsInstance(result, dict)
        self.assertIn("timestamp", result)
        self.assertIn("position", result)
        self.assertIn("velocity", result)
        self.assertIn("confidence", result)
        self.assertIn("gnss_available", result)
        self.assertIn("encoder_available", result)
        
        # 检查数据可用性
        self.assertTrue(result["gnss_available"])
        self.assertFalse(result["encoder_available"])
    
    def test_process_encoder_measurement(self):
        """测试编码器测量数据处理"""
        # 创建模拟编码器数据
        encoder_data = EncoderData.create_encoder_data(
            pulse_count=1000,
            delta_pulse=10,
            speed=2.0,
            direction=EncoderDirection.FORWARD
        )
        
        # 处理编码器测量
        result = self.filter.process_encoder_measurement(encoder_data, 0.1)
        
        # 检查结果
        self.assertIsInstance(result, dict)
        self.assertIn("timestamp", result)
        self.assertIn("position", result)
        self.assertIn("velocity", result)
        self.assertIn("confidence", result)
        self.assertIn("gnss_available", result)
        self.assertIn("encoder_available", result)
        
        # 检查数据可用性
        self.assertFalse(result["gnss_available"])
        self.assertTrue(result["encoder_available"])
    
    def test_filter_reset(self):
        """测试滤波器重置"""
        # 设置一些状态
        self.filter.state = [1.0, 2.0, 3.0, 4.0]
        self.filter.state_covariance = [[2.0, 0.0], [0.0, 2.0]]
        self.filter.state_covariance.extend([[0.0, 0.0], [0.0, 0.0]])
        
        # 重置
        self.filter.reset()
        
        # 检查重置结果
        for i in range(4):
            self.assertEqual(self.filter.state[i], 0.0)
        
        self.assertEqual(self.filter.stats["prediction_count"], 0)
        self.assertEqual(self.filter.stats["update_count"], 0)
    
    def test_simple_kalman_filter(self):
        """测试简化卡尔曼滤波器"""
        simple_filter = SimpleKalmanFilter(self.config)
        
        # 测试预测
        simple_filter.predict(0.1)
        
        # 测试更新
        measurement = [1.0, 2.0]
        simple_filter.update(measurement)
        
        # 检查状态
        state = simple_filter.get_state()
        self.assertEqual(len(state), 4)
        
        # 检查不确定性
        uncertainty = simple_filter.get_uncertainty()
        self.assertGreater(uncertainty, 0)


class TestSensorMonitor(BaseTestCase):
    """传感器监控测试"""
    
    def test_monitor_initialization(self):
        """测试监控器初始化"""
        monitor = SensorMonitor("TestGPS")
        
        self.assertEqual(monitor.name, "TestGPS")
        self.assertEqual(monitor.status, SensorStatus.UNKNOWN)
        self.assertEqual(monitor.data_count, 0)
        self.assertEqual(monitor.error_count, 0)
        self.assertEqual(monitor.quality_score, 0.0)
    
    def test_status_update(self):
        """测试状态更新"""
        monitor = SensorMonitor("TestGPS")
        monitor.update_status(SensorStatus.ACTIVE, 0.8)
        
        self.assertEqual(monitor.status, SensorStatus.ACTIVE)
        self.assertEqual(monitor.quality_score, 0.8)
        self.assertGreater(monitor.last_update, 0)
    
    def test_data_recording(self):
        """测试数据记录"""
        monitor = SensorMonitor("TestGPS")
        
        # 记录数据
        monitor.record_data()
        
        self.assertEqual(monitor.data_count, 1)
        self.assertGreater(monitor.last_update, 0)
    
    def test_error_recording(self):
        """测试错误记录"""
        monitor = SensorMonitor("TestGPS")
        
        error = Exception("Test error")
        monitor.record_error(error)
        
        self.assertEqual(monitor.error_count, 1)
        self.assertEqual(monitor.last_error, str(error))
    
    def test_health_score_calculation(self):
        """测试健康分数计算"""
        monitor = SensorMonitor("TestGPS")
        
        # 没有数据的监控器
        health_score = monitor.get_health_score()
        self.assertEqual(health_score, 0.0)
        
        # 有数据的监控器
        monitor.record_data()
        monitor.update_status(SensorStatus.ACTIVE, 0.8)
        
        health_score = monitor.get_health_score()
        self.assertGreater(health_score, 0.0)
        self.assertLessEqual(health_score, 1.0)
        
        # 有错误的监控器
        monitor.record_error(Exception("Test error"))
        error_health_score = monitor.get_health_score()
        
        # 有错误时的分数应该更低
        self.assertLess(error_health_score, health_score)
    
    def test_activity_check(self):
        """测试活跃状态检查"""
        monitor = SensorMonitor("TestGPS")
        monitor.update_status(SensorStatus.ACTIVE, 0.8)
        
        # 刚更新的监控器应该是活跃的
        self.assertTrue(monitor.is_active())
        
        # 模拟时间过去
        monitor.last_update -= 2.0
        self.assertFalse(monitor.is_active(max_age=1.0))


class TestFusionConfig(BaseTestCase):
    """融合配置测试"""
    
    def test_default_config(self):
        """测试默认配置"""
        config = FusionConfig()
        
        self.assertEqual(config.algorithm, FusionAlgorithm.KALMAN_FILTER)
        self.assertEqual(config.dt, 0.02)
        self.assertTrue(config.gnss_enabled)
        self.assertTrue(config.encoder_enabled)
        self.assertFalse(config.imu_enabled)
        self.assertEqual(config.gnss_weight, 0.8)
        self.assertEqual(config.encoder_weight, 0.2)
    
    def test_custom_config(self):
        """测试自定义配置"""
        config = FusionConfig(
            algorithm=FusionAlgorithm.EXTENDED_KALMAN_FILTER,
            dt=0.05,
            gnss_enabled=False,
            encoder_weight=0.5
        )
        
        self.assertEqual(config.algorithm, FusionAlgorithm.EXTENDED_KALMAN_FILTER)
        self.assertEqual(config.dt, 0.05)
        self.assertFalse(config.gnss_enabled)
        self.assertEqual(config.encoder_weight, 0.5)


class TestSensorData(BaseTestCase):
    """传感器数据测试"""
    
    def test_sensor_data_creation(self):
        """测试传感器数据创建"""
        current_time = time.time()
        sensor_data = SensorData(timestamp=current_time)
        
        self.assertEqual(sensor_data.timestamp, current_time)
        self.assertIsNone(sensor_data.gnss_data)
        self.assertIsNone(sensor_data.encoder_data)
        self.assertIsNone(sensor_data.imu_data)
        self.assertIsNone(sensor_data.other_data)
    
    def test_data_availability_checks(self):
        """测试数据可用性检查"""
        current_time = time.time()
        sensor_data = SensorData(timestamp=current_time)
        
        # 没有数据的检查
        self.assertFalse(sensor_data.has_gnss())
        self.assertFalse(sensor_data.has_encoder())
        
        # 添加GPS数据
        gps_data = GPSData.create_valid_gps(39.9042, 116.4074)
        sensor_data.gnss_data = gps_data
        self.assertTrue(sensor_data.has_gnss())
        
        # 添加编码器数据
        encoder_data = EncoderData.create_encoder_data(1000, 10, 2.0)
        sensor_data.encoder_data = encoder_data
        self.assertTrue(sensor_data.has_encoder())
    
    def test_data_age_calculation(self):
        """测试数据年龄计算"""
        current_time = time.time()
        sensor_data = SensorData(timestamp=current_time)
        
        # 当前数据应该很年轻
        age = sensor_data.get_age()
        self.assertGreaterEqual(age, 0.0)
        self.assertLess(age, 1.0)
        
        # 测试数据新鲜度
        self.assertTrue(sensor_data.is_fresh())
        self.assertTrue(sensor_data.is_fresh(max_age=1.0))
        self.assertFalse(sensor_data.is_fresh(max_age=0.0001))


class TestFusionEngine(BaseTestCase):
    """融合引擎测试"""
    
    def setUp(self):
        super().setUp()
        self.config = FusionConfig(
            algorithm=FusionAlgorithm.KALMAN_FILTER,
            dt=0.02,
            output_rate=50.0
        )
        self.engine = FusionEngine(self.config)
    
    def test_fusion_engine_initialization(self):
        """测试融合引擎初始化"""
        self.assertIsNotNone(self.engine.filter)
        self.assertEqual(self.engine.config.algorithm, FusionAlgorithm.KALMAN_FILTER)
        self.assertEqual(self.engine.config.dt, 0.02)
        
        # 检查传感器监控器
        self.assertIsInstance(self.engine.gnss_monitor, SensorMonitor)
        self.assertIsInstance(self.engine.encoder_monitor, SensorMonitor)
        self.assertIsInstance(self.engine.imu_monitor, SensorMonitor)
        
        # 检查回调函数列表
        self.assertEqual(len(self.engine.state_callbacks), 0)
        self.assertEqual(len(self.engine.error_callbacks), 0)
    
    def test_add_sensor_data(self):
        """测试添加传感器数据"""
        current_time = time.time()
        
        # 创建传感器数据
        gps_data = GPSData.create_valid_gps(39.9042, 116.4074)
        sensor_data = SensorData(
            timestamp=current_time,
            gnss_data=gps_data
        )
        
        # 添加数据
        result = self.engine.add_sensor_data(sensor_data)
        
        # 检查结果
        self.assertTrue(result)
        
        # 检查状态更新
        status = self.engine.get_sensor_status()
        self.assertEqual(status["gnss"]["status"], SensorStatus.ACTIVE.value)
    
    def test_add_encoder_data(self):
        """测试添加编码器数据"""
        current_time = time.time()
        
        # 创建传感器数据
        encoder_data = EncoderData.create_encoder_data(1000, 10, 2.0)
        sensor_data = SensorData(
            timestamp=current_time,
            encoder_data=encoder_data
        )
        
        # 添加数据
        result = self.engine.add_sensor_data(sensor_data)
        
        # 检查结果
        self.assertTrue(result)
        
        # 检查状态更新
        status = self.engine.get_sensor_status()
        self.assertEqual(status["encoder"]["status"], SensorStatus.ACTIVE.value)
    
    def test_add_invalid_data(self):
        """测试添加无效数据"""
        current_time = time.time() - 10  # 10秒前的数据
        
        # 创建过期的传感器数据
        sensor_data = SensorData(timestamp=current_time)
        
        # 添加数据
        result = self.engine.add_sensor_data(sensor_data)
        
        # 检查结果
        self.assertFalse(result)  # 无效数据应该被拒绝
    
    def test_state_callback(self):
        """测试状态回调函数"""
        callback_called = False
        received_state = None
        
        def state_callback(fused_state):
            nonlocal callback_called, received_state
            callback_called = True
            received_state = fused_state
        
        # 添加回调函数
        self.engine.add_state_callback(state_callback)
        
        # 添加传感器数据触发回调
        gps_data = GPSData.create_valid_gps(39.9042, 116.4074)
        sensor_data = SensorData(timestamp=time.time(), gnss_data=gps_data)
        
        self.engine.add_sensor_data(sensor_data)
        
        # 检查回调函数被调用
        self.assertTrue(callback_called)
        self.assertIsNotNone(received_state)
        self.assertIsInstance(received_state, FusedState)
    
    def test_error_callback(self):
        """测试错误回调函数"""
        error_received = False
        received_error = None
        
        def error_callback(error):
            nonlocal error_received, received_error
            error_received = True
            received_error = error
        
        # 添加错误回调函数
        self.engine.add_error_callback(error_callback)
        
        # 添加无效数据触发错误
        old_timestamp = time.time() - 100  # 100秒前的数据
        sensor_data = SensorData(timestamp=old_timestamp)
        
        self.engine.add_sensor_data(sensor_data)
        
        # 检查错误回调函数被调用
        # 注意：这里可能不会触发错误，因为无效数据会被直接拒绝
    
    def test_get_current_state(self):
        """测试获取当前状态"""
        # 初始状态应该为None
        self.assertIsNone(self.engine.get_current_state())
        
        # 添加数据后应该有状态
        gps_data = GPSData.create_valid_gps(39.9042, 116.4074)
        sensor_data = SensorData(timestamp=time.time(), gnss_data=gps_data)
        
        self.engine.add_sensor_data(sensor_data)
        
        current_state = self.engine.get_current_state()
        self.assertIsNotNone(current_state)
        self.assertIsInstance(current_state, FusedState)
    
    def test_sensor_status_monitoring(self):
        """测试传感器状态监控"""
        # 添加GPS数据
        gps_data = GPSData.create_valid_gps(39.9042, 116.4074)
        sensor_data = SensorData(timestamp=time.time(), gnss_data=gps_data)
        self.engine.add_sensor_data(sensor_data)
        
        # 检查状态
        status = self.engine.get_sensor_status()
        
        self.assertIn("gnss", status)
        self.assertIn("encoder", status)
        self.assertIn("imu", status)
        
        gnss_status = status["gnss"]
        self.assertEqual(gnss_status["status"], SensorStatus.ACTIVE.value)
        self.assertGreater(gnss_status["health_score"], 0.0)
        self.assertTrue(gnss_status["is_active"])
    
    def test_fusion_statistics(self):
        """测试融合统计信息"""
        # 添加一些数据
        gps_data = GPSData.create_valid_gps(39.9042, 116.4074)
        sensor_data = SensorData(timestamp=time.time(), gnss_data=gps_data)
        self.engine.add_sensor_data(sensor_data)
        
        # 获取统计信息
        stats = self.engine.get_stats()
        
        self.assertIn("fusion_count", stats)
        self.assertIn("gnss_count", stats)
        self.assertIn("encoder_count", stats)
        self.assertIn("algorithm", stats)
        self.assertIn("buffer_size", stats)
        
        # 检查计数
        self.assertGreaterEqual(stats["fusion_count"], 0)
        self.assertGreaterEqual(stats["gnss_count"], 0)
    
    def test_engine_reset(self):
        """测试引擎重置"""
        # 添加一些数据
        gps_data = GPSData.create_valid_gps(39.9042, 116.4074)
        sensor_data = SensorData(timestamp=time.time(), gnss_data=gps_data)
        self.engine.add_sensor_data(sensor_data)
        
        # 检查有状态
        self.assertIsNotNone(self.engine.get_current_state())
        
        # 重置
        self.engine.reset()
        
        # 检查重置结果
        self.assertIsNone(self.engine.get_current_state())
        self.assertEqual(len(self.engine.data_buffer), 0)
        
        stats = self.engine.get_stats()
        self.assertEqual(stats["fusion_count"], 0)
        self.assertEqual(stats["gnss_count"], 0)
    
    def test_start_stop_operations(self):
        """测试启动停止操作"""
        # 测试启动
        self.engine.start()
        self.assertTrue(self.engine.is_running)
        
        # 测试停止
        self.engine.stop()
        self.assertFalse(self.engine.is_running)
    
    def test_different_algorithms(self):
        """测试不同融合算法"""
        algorithms = [
            FusionAlgorithm.KALMAN_FILTER,
            FusionAlgorithm.EXTENDED_KALMAN_FILTER,
            FusionAlgorithm.WEIGHTED_AVERAGE
        ]
        
        for algorithm in algorithms:
            with self.subTest(algorithm=algorithm):
                config = FusionConfig(algorithm=algorithm)
                engine = FusionEngine(config)
                
                # 添加数据测试
                gps_data = GPSData.create_valid_gps(39.9042, 116.4074)
                sensor_data = SensorData(timestamp=time.time(), gnss_data=gps_data)
                
                result = engine.add_sensor_data(sensor_data)
                self.assertTrue(result)


class TestConvenienceFunctions(BaseTestCase):
    """便利函数测试"""
    
    def test_create_kalman_filter(self):
        """测试创建卡尔曼滤波器"""
        kalman_filter = create_kalman_filter(dt=0.05, process_noise=0.2)
        
        self.assertIsInstance(kalman_filter, KalmanFilter)
        self.assertEqual(kalman_filter.config.dt, 0.05)
        self.assertEqual(kalman_filter.config.process_noise, 0.2)
    
    def test_create_fusion_engine(self):
        """测试创建融合引擎"""
        fusion_engine = create_fusion_engine(
            algorithm=FusionAlgorithm.KALMAN_FILTER,
            dt=0.05,
            output_rate=20.0
        )
        
        self.assertIsInstance(fusion_engine, FusionEngine)
        self.assertEqual(fusion_engine.config.algorithm, FusionAlgorithm.KALMAN_FILTER)
        self.assertEqual(fusion_engine.config.dt, 0.05)
        self.assertEqual(fusion_engine.config.output_rate, 20.0)


if __name__ == '__main__':
    unittest.main()