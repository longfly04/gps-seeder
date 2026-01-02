"""
传感器模块测试
"""
import unittest
import time
import threading
from datetime import datetime
from unittest.mock import Mock, patch, MagicMock
from tests import BaseTestCase, MockDataGenerator
from src.sensors.gnss_receiver import GNSSReceiver, GNSSConfig, create_gnss_receiver
from src.sensors.nmea_parser import NMEAParser, create_parser
from src.sensors.encoder_reader import (
    EncoderReader, EncoderConfig, 
    SimulatedEncoderReader,
    create_encoder_reader, create_simulated_encoder_reader
)
from src.models.gps_data import GPSData, GPSQuality, RTKStatus
from src.models.encoder_data import EncoderData, EncoderDirection


class TestNMEAParser(BaseTestCase):
    """NMEA解析器测试"""
    
    def setUp(self):
        super().setUp()
        self.parser = NMEAParser()
    
    def test_parser_initialization(self):
        """测试解析器初始化"""
        self.assertIsInstance(self.parser, NMEAParser)
        self.assertIsNotNone(self.parser.last_gps_data)
        
        # 检查消息计数初始化
        message_counts = self.parser.get_message_counts()
        self.assertIn("GGA", message_counts)
        self.assertIn("RMC", message_counts)
        self.assertIn("VTG", message_counts)
        self.assertEqual(message_counts["GGA"], 0)
    
    def test_parse_gga_sentence(self):
        """测试GGA语句解析"""
        gga_sentence = "$GPGGA,123519,4807.038,N,01131.000,E,1,08,0.9,545.4,M,46.9,M,,*47"
        
        gps_data = self.parser.parse_gga(gga_sentence)
        
        self.assertIsNotNone(gps_data)
        if gps_data is not None:
            self.assertEqual(gps_data.quality, GPSQuality.GPS_SPS)
            self.assertEqual(gps_data.satellite_count, 8)
            self.assertAlmostEqual(gps_data.hdop, 0.9, places=2)
            self.assertAlmostEqual(gps_data.altitude, 545.4, places=1)
    
    def test_parse_rmc_sentence(self):
        """测试RMC语句解析"""
        # 先解析GGA数据
        gga_sentence = "$GPGGA,123519,4807.038,N,01131.000,E,1,08,0.9,545.4,M,46.9,M,,*47"
        self.parser.parse_gga(gga_sentence)
        
        # 解析RMC数据
        rmc_sentence = "$GPRMC,123519,A,4807.038,N,01131.000,E,022.4,084.4,230394,003.1,W*6A"
        gps_data = self.parser.parse_rmc(rmc_sentence)
        
        self.assertIsNotNone(gps_data)
        if gps_data is not None:
            self.assertAlmostEqual(gps_data.speed, 22.4 * 0.514444, places=2)  # 节转m/s
            self.assertAlmostEqual(gps_data.heading, 84.4, places=1)
    
    def test_parse_vtg_sentence(self):
        """测试VTG语句解析"""
        # 先解析GGA数据
        gga_sentence = "$GPGGA,123519,4807.038,N,01131.000,E,1,08,0.9,545.4,M,46.9,M,,*47"
        self.parser.parse_gga(gga_sentence)
        
        # 解析VTG数据
        vtg_sentence = "$GPVTG,084.4,T,085.2,M,022.4,N,041.5,K*6E"
        gps_data = self.parser.parse_vtg(vtg_sentence)
        
        self.assertIsNotNone(gps_data)
        if gps_data is not None:
            self.assertAlmostEqual(gps_data.speed, 22.4 * 0.514444, places=2)  # 节转m/s
            self.assertAlmostEqual(gps_data.heading, 84.4, places=1)
    
    def test_parse_invalid_sentences(self):
        """测试无效语句解析"""
        # 空语句
        self.assertIsNone(self.parser.parse(""))
        
        # 无效语句
        self.assertIsNone(self.parser.parse("INVALID SENTENCE"))
        
        # 无校验和的语句
        gps_data = self.parser.parse("$GPGGA,123519,4807.038,N,01131.000,E,1,08,0.9,545.4,M,46.9,M,,")
        self.assertIsNotNone(gps_data)  # 应该能解析基本数据
    
    def test_checksum_validation(self):
        """测试校验和验证"""
        # 正确的校验和
        valid_sentence = "$GPGGA,123519,4807.038,N,01131.000,E,1,08,0.9,545.4,M,46.9,M,,*47"
        self.assertTrue(self.parser.validate_checksum(valid_sentence))
        
        # 错误的校验和
        invalid_sentence = "$GPGGA,123519,4807.038,N,01131.000,E,1,08,0.9,545.4,M,46.9,M,,*00"
        self.assertFalse(self.parser.validate_checksum(invalid_sentence))
        
        # 无校验和
        no_checksum = "$GPGGA,123519,4807.038,N,01131.000,E,1,08,0.9,545.4,M,46.9,M,,"
        self.assertFalse(self.parser.validate_checksum(no_checksum))
    
    def test_message_counting(self):
        """测试消息计数"""
        initial_counts = self.parser.get_message_counts()
        
        # 解析不同类型的语句
        self.parser.parse("$GPGGA,123519,4807.038,N,01131.000,E,1,08,0.9,545.4,M,46.9,M,,*47")
        self.parser.parse("$GPRMC,123519,A,4807.038,N,01131.000,E,022.4,084.4,230394,003.1,W*6A")
        self.parser.parse("$GPVTG,084.4,T,085.2,M,022.4,N,041.5,K*6E")
        
        final_counts = self.parser.get_message_counts()
        
        self.assertEqual(final_counts["GGA"], initial_counts["GGA"] + 1)
        self.assertEqual(final_counts["RMC"], initial_counts["RMC"] + 1)
        self.assertEqual(final_counts["VTG"], initial_counts["VTG"] + 1)
    
    def test_coordinate_parsing(self):
        """测试坐标解析"""
        # 测试纬度解析
        latitude = self.parser._parse_latitude("4807.038", "N")
        self.assertIsNotNone(latitude)
        if latitude is not None:
            self.assertAlmostEqual(latitude, 48.117300, places=5)
        
        latitude_south = self.parser._parse_latitude("4807.038", "S")
        self.assertIsNotNone(latitude_south)
        if latitude_south is not None:
            self.assertAlmostEqual(latitude_south, -48.117300, places=5)
        
        # 测试经度解析
        longitude = self.parser._parse_longitude("01131.000", "E")
        self.assertIsNotNone(longitude)
        if longitude is not None:
            self.assertAlmostEqual(longitude, 11.516667, places=5)
        
        longitude_west = self.parser._parse_longitude("01131.000", "W")
        self.assertIsNotNone(longitude_west)
        if longitude_west is not None:
            self.assertAlmostEqual(longitude_west, -11.516667, places=5)
    
    def test_timestamp_parsing(self):
        """测试时间戳解析"""
        # 测试时间解析
        timestamp = self.parser._parse_timestamp("123519")
        self.assertEqual(timestamp.hour, 12)
        self.assertEqual(timestamp.minute, 35)
        self.assertEqual(timestamp.second, 19)
        
        # 测试带小数的时间
        timestamp_with_ms = self.parser._parse_timestamp("123519.123")
        self.assertEqual(timestamp_with_ms.hour, 12)
        self.assertEqual(timestamp_with_ms.minute, 35)
        self.assertEqual(timestamp_with_ms.second, 19)
        self.assertGreater(timestamp_with_ms.microsecond, 0)
    
    def test_invalid_coordinate_parsing(self):
        """测试无效坐标解析"""
        # 空字符串
        self.assertIsNone(self.parser._parse_latitude("", "N"))
        self.assertIsNone(self.parser._parse_longitude("", "E"))
        
        # 无效格式
        self.assertIsNone(self.parser._parse_latitude("invalid", "N"))
        self.assertIsNone(self.parser._parse_longitude("invalid", "E"))


class TestSimulatedEncoderReader(BaseTestCase):
    """模拟编码器读取器测试"""
    
    def setUp(self):
        super().setUp()
        self.config = EncoderConfig(
            pulses_per_revolution=40000,
            wheel_diameter=0.5
        )
        self.encoder = SimulatedEncoderReader(self.config)
    
    def test_simulated_encoder_initialization(self):
        """测试模拟编码器初始化"""
        self.assertIsInstance(self.encoder, SimulatedEncoderReader)
        self.assertEqual(self.encoder.simulation_speed, 1.0)
        self.assertEqual(self.encoder.direction, EncoderDirection.FORWARD)
    
    def test_simulated_encoder_connection(self):
        """测试模拟编码器连接"""
        result = self.encoder.connect()
        self.assertTrue(result)
        self.assertTrue(self.encoder.is_connected)
    
    def test_simulated_pulse_reading(self):
        """测试模拟脉冲读取"""
        self.encoder.connect()
        
        # 第一次读取
        count1 = self.encoder._read_pulse_count()
        self.assertIsNotNone(count1)
        
        # 等待一段时间
        time.sleep(0.1)
        
        # 第二次读取应该有不同的值
        count2 = self.encoder._read_pulse_count()
        self.assertIsNotNone(count2)
        if count1 is not None and count2 is not None:
            self.assertGreaterEqual(count2, count1)
    
    def test_simulation_speed_setting(self):
        """测试模拟速度设置"""
        self.encoder.set_simulation_speed(2.5)
        self.assertEqual(self.encoder.simulation_speed, 2.5)
        
        # 测试负速度（应该被限制为0）
        self.encoder.set_simulation_speed(-1.0)
        self.assertEqual(self.encoder.simulation_speed, 0.0)
    
    def test_simulation_direction_setting(self):
        """测试模拟方向设置"""
        self.encoder.set_simulation_direction(EncoderDirection.BACKWARD)
        self.assertEqual(self.encoder.direction, EncoderDirection.BACKWARD)
        
        self.encoder.set_simulation_direction(EncoderDirection.FORWARD)
        self.assertEqual(self.encoder.direction, EncoderDirection.FORWARD)
    
    def test_encoder_status(self):
        """测试编码器状态"""
        self.encoder.connect()
        
        status = self.encoder.get_status()
        self.assertIn("connected", status)
        self.assertIn("current_speed", status)
        self.assertIn("displacement", status)
        self.assertTrue(status["connected"])
    
    def test_encoder_reset(self):
        """测试编码器重置"""
        self.encoder.connect()
        self.encoder.set_simulation_speed(2.0)
        
        # 读取一些数据
        self.encoder._read_pulse_count()
        time.sleep(0.1)
        self.encoder._read_pulse_count()
        
        # 重置
        self.encoder.reset_encoder()
        
        # 检查状态
        self.assertEqual(self.encoder.last_pulse_count, 0)
        self.assertIsNone(self.encoder.last_timestamp)
        self.assertIsNone(self.encoder.last_encoder_data)
        self.assertEqual(self.encoder.stats["total_readings"], 0)


class TestEncoderConfig(BaseTestCase):
    """编码器配置测试"""
    
    def test_default_config(self):
        """测试默认配置"""
        config = EncoderConfig()
        
        self.assertEqual(config.port, "/dev/ttyUSB1")
        self.assertEqual(config.pulses_per_revolution, 40000)
        self.assertEqual(config.wheel_diameter, 0.5)
        self.assertTrue(config.enable_direction_detection)
    
    def test_custom_config(self):
        """测试自定义配置"""
        config = EncoderConfig(
            port="/dev/ttyUSB2",
            pulses_per_revolution=20000,
            wheel_diameter=0.6,
            min_update_frequency=100.0
        )
        
        self.assertEqual(config.port, "/dev/ttyUSB2")
        self.assertEqual(config.pulses_per_revolution, 20000)
        self.assertEqual(config.wheel_diameter, 0.6)
        self.assertEqual(config.min_update_frequency, 100.0)


class TestGNSSConfig(BaseTestCase):
    """GNSS配置测试"""
    
    def test_default_gnss_config(self):
        """测试默认GNSS配置"""
        config = GNSSConfig()
        
        self.assertEqual(config.port, "/dev/ttyUSB0")
        self.assertEqual(config.baudrate, 115200)
        self.assertEqual(config.timeout, 1.0)
        self.assertTrue(config.enable_rtk)
        self.assertEqual(config.min_satellites, 4)
    
    def test_custom_gnss_config(self):
        """测试自定义GNSS配置"""
        config = GNSSConfig(
            port="/dev/ttyUSB1",
            baudrate=57600,
            enable_rtk=False,
            rtcm_server="192.168.1.100"
        )
        
        self.assertEqual(config.port, "/dev/ttyUSB1")
        self.assertEqual(config.baudrate, 57600)
        self.assertFalse(config.enable_rtk)
        self.assertEqual(config.rtcm_server, "192.168.1.100")


class TestConvenienceFunctions(BaseTestCase):
    """便利函数测试"""
    
    def test_create_gnss_receiver(self):
        """测试创建GNSS接收机"""
        receiver = create_gnss_receiver("/dev/ttyUSB1", 57600)
        self.assertIsInstance(receiver, GNSSReceiver)
        self.assertEqual(receiver.config.port, "/dev/ttyUSB1")
        self.assertEqual(receiver.config.baudrate, 57600)
    
    def test_create_encoder_reader(self):
        """测试创建编码器读取器"""
        reader = create_encoder_reader("/dev/ttyUSB2", 20000, 0.6)
        self.assertIsInstance(reader, EncoderReader)
        self.assertEqual(reader.config.port, "/dev/ttyUSB2")
        self.assertEqual(reader.config.pulses_per_revolution, 20000)
        self.assertEqual(reader.config.wheel_diameter, 0.6)
    
    def test_create_simulated_encoder_reader(self):
        """测试创建模拟编码器读取器"""
        reader = create_simulated_encoder_reader(pulses_per_revolution=20000)
        self.assertIsInstance(reader, SimulatedEncoderReader)
        self.assertEqual(reader.config.pulses_per_revolution, 20000)
    
    def test_create_parser(self):
        """测试创建解析器"""
        parser = create_parser()
        self.assertIsInstance(parser, NMEAParser)


class TestErrorHandling(BaseTestCase):
    """错误处理测试"""
    
    def test_nmea_parser_error_handling(self):
        """测试NMEA解析器错误处理"""
        parser = NMEAParser()
        
        # 测试无效语句
        self.assertIsNone(parser.parse("invalid"))
        
        # 测试格式错误的语句
        invalid_gga = "$GPGGA,invalid_data*XX"
        self.assertIsNone(parser.parse(invalid_gga))
    
    def test_encoder_error_handling(self):
        """测试编码器错误处理"""
        config = EncoderConfig(port="/dev/nonexistent")
        encoder = EncoderReader(config)
        
        # 尝试连接不存在的串口
        with patch('serial.Serial') as mock_serial:
            mock_serial.side_effect = Exception("Connection failed")
            
            with self.assertRaises(Exception):
                encoder.connect()
    
    @patch('serial.Serial')
    @patch('serial.tools.list_ports.comports')
    def test_encoder_port_not_found(self, mock_ports, mock_serial):
        """测试编码器端口不存在"""
        mock_ports.return_value = []
        
        encoder = EncoderReader(EncoderConfig(port="/dev/nonexistent"))
        
        with self.assertRaises(Exception):
            encoder.connect()


if __name__ == '__main__':
    unittest.main()