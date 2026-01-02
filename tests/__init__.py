"""
GPS播种机项目测试包
"""
import unittest
import logging
import math
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional

# 配置测试日志
logging.basicConfig(level=logging.INFO)
test_logger = logging.getLogger("GPSSeederTests")


class BaseTestCase(unittest.TestCase):
    """基础测试类"""
    
    def setUp(self):
        """测试前设置"""
        self.test_logger = test_logger
        self.start_time = datetime.now()
        
    def tearDown(self):
        """测试后清理"""
        elapsed = datetime.now() - self.start_time
        self.test_logger.info(f"测试 {self._testMethodName} 完成，耗时: {elapsed.total_seconds():.3f}s")
    



class MockDataGenerator:
    """模拟数据生成器"""
    
    @staticmethod
    def create_gps_data(latitude: float = 39.9042, longitude: float = 116.4074,
                       altitude: float = 50.0, speed: float = 2.0,
                       heading: float = 0.0, quality: str = "GPS_SPS") -> Dict[str, Any]:
        """创建GPS测试数据"""
        from src.models.gps_data import GPSQuality, RTKStatus
        
        return {
            "timestamp": datetime.now(),
            "latitude": latitude,
            "longitude": longitude,
            "altitude": altitude,
            "speed": speed,
            "heading": heading,
            "quality": getattr(GPSQuality, quality, GPSQuality.GPS_SPS),
            "satellite_count": 8,
            "rtk_status": RTKStatus.FIXED,
            "hdop": 1.2,
            "vdop": 1.5,
            "pdop": 1.8,
        }
    
    @staticmethod
    def create_encoder_data(pulse_count: int = 1000, delta_pulse: int = 10,
                           speed: float = 2.0, direction: str = "FORWARD") -> Dict[str, Any]:
        """创建编码器测试数据"""
        from src.models.encoder_data import EncoderDirection
        
        return {
            "timestamp": datetime.now(),
            "pulse_count": pulse_count,
            "delta_pulse": delta_pulse,
            "speed": speed,
            "direction": getattr(EncoderDirection, direction, EncoderDirection.FORWARD),
        }
    
    @staticmethod
    def create_fused_state(position_x: float = 0.0, position_y: float = 0.0,
                          velocity_x: float = 2.0, velocity_y: float = 0.0,
                          heading: float = 0.0, confidence: float = 0.95) -> Dict[str, Any]:
        """创建融合状态测试数据"""
        return {
            "timestamp": datetime.now(),
            "position": (position_x, position_y),
            "velocity": (velocity_x, velocity_y),
            "heading": heading,
            "confidence": confidence,
            "gnss_available": True,
            "encoder_available": True,
        }
    
    @staticmethod
    def create_plot_data(plot_id: int = 1, start_x: float = 0.0, start_y: float = 0.0,
                        length: float = 5.0, interval: float = 1.0,
                        density: int = 25, seed_type: str = "type_a") -> Dict[str, Any]:
        """创建小区测试数据"""
        from src.models.plot import PlotStatus
        
        return {
            "plot_id": plot_id,
            "start_x": start_x,
            "start_y": start_y,
            "length": length,
            "interval": interval,
            "density": density,
            "seed_type": seed_type,
            "scheduled_time": datetime.now(),
            "status": PlotStatus.PENDING,
        }
    
    @staticmethod
    def generate_gps_trajectory(start_lat: float, start_lon: float, 
                               distance: float, heading: float, num_points: int = 100) -> List[Dict[str, Any]]:
        """生成GPS轨迹数据"""
        trajectory = []
        
        # 计算每个点的距离增量
        step_distance = distance / num_points
        
        for i in range(num_points):
            # 计算当前位置
            current_distance = step_distance * i
            
            # 简化的平面坐标计算
            lat_offset = (current_distance * math.cos(math.radians(heading))) / 111000.0  # 大约每度111km
            lon_offset = (current_distance * math.sin(math.radians(heading))) / (111000.0 * math.cos(math.radians(start_lat)))
            
            lat = start_lat + lat_offset
            lon = start_lon + lon_offset
            
            trajectory.append(MockDataGenerator.create_gps_data(
                latitude=lat, 
                longitude=lon,
                speed=2.0,  # 简化测试
                heading=heading,
            ))
        
        return trajectory
    
    @staticmethod
    def create_test_nmea_sentences() -> List[str]:
        """创建测试NMEA语句"""
        return [
            "$GPGGA,123519,4807.038,N,01131.000,E,1,08,0.9,545.4,M,46.9,M,,*47",
            "$GPGSA,A,3,04,05,,09,10,,,24,26,28,,,1.7,0.9,1.5*34",
            "$GPRMC,123519,A,4807.038,N,01131.000,E,022.4,084.4,230394,003.1,W*6A",
            "$GPVTG,084.4,T,085.2,M,022.4,N,041.5,K*6E",
        ]


class TestDataManager:
    """测试数据管理器"""
    
    def __init__(self):
        self.test_data = {}
    
    def add_test_data(self, key: str, data: Any):
        """添加测试数据"""
        self.test_data[key] = data
    
    def get_test_data(self, key: str, default=None):
        """获取测试数据"""
        return self.test_data.get(key, default)
    
    def clear_test_data(self):
        """清空测试数据"""
        self.test_data.clear()
    
    def load_test_scenarios(self):
        """加载测试场景"""
        # 正常GPS信号场景
        self.add_test_data("normal_gps", {
            "trajectory": MockDataGenerator.generate_gps_trajectory(39.9042, 116.4074, 100, 0, 50),
            "expected_position_accuracy": 0.1,  # 米
            "expected_speed_accuracy": 0.05,   # m/s
        })
        
        # GNSS信号丢失场景
        self.add_test_data("gps_lost", {
            "trajectory": MockDataGenerator.generate_gps_trajectory(39.9042, 116.4074, 100, 45, 50),
            "gps_loss_points": [20, 21, 22, 23, 24],  # GPS信号丢失的点
            "expected_prediction_time": 30.0,  # 秒
            "expected_prediction_accuracy": 0.5,  # 米
        })
        
        # 编码器故障场景
        self.add_test_data("encoder_fault", {
            "trajectory": MockDataGenerator.generate_gps_trajectory(39.9042, 116.4074, 100, 90, 50),
            "encoder_fault_points": [15, 16, 17],
            "expected_fallback_accuracy": 1.0,  # 米
        })
        
        # RTK固定解场景
        self.add_test_data("rtk_fixed", {
            "trajectory": MockDataGenerator.generate_gps_trajectory(39.9042, 116.4074, 100, 135, 50),
            "rtk_quality": "REAL_TIME_KINEMATIC",
            "expected_position_accuracy": 0.02,  # 米
        })


# 全局测试数据管理器实例
test_data_manager = TestDataManager()