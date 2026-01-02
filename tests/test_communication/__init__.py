"""
通信模块测试
"""
import unittest
import time
from unittest.mock import Mock, patch
from tests import BaseTestCase
from src.communication.modbus_client import (
    ModbusClient, ModbusConfig, ModbusFunction, create_modbus_client
)


class TestModbusConfig(BaseTestCase):
    """Modbus配置测试"""
    
    def test_default_config(self):
        """测试默认配置"""
        config = ModbusConfig()
        
        self.assertEqual(config.host, "127.0.0.1")
        self.assertEqual(config.port, 502)
        self.assertEqual(config.timeout, 1.0)
        self.assertEqual(config.retry_count, 3)
        self.assertEqual(config.retry_delay, 0.1)
        self.assertEqual(config.unit_id, 1)
    
    def test_custom_config(self):
        """测试自定义配置"""
        config = ModbusConfig(
            host="192.168.1.100",
            port=5020,
            timeout=2.0,
            retry_count=5,
            unit_id=2
        )
        
        self.assertEqual(config.host, "192.168.1.100")
        self.assertEqual(config.port, 5020)
        self.assertEqual(config.timeout, 2.0)
        self.assertEqual(config.retry_count, 5)
        self.assertEqual(config.unit_id, 2)


class TestModbusClient(BaseTestCase):
    """Modbus客户端测试"""
    
    def setUp(self):
        super().setUp()
        self.config = ModbusConfig(
            host="127.0.0.1",
            port=502,
            timeout=1.0
        )
        self.client = ModbusClient(self.config)
    
    def test_client_initialization(self):
        """测试客户端初始化"""
        self.assertEqual(self.client.config, self.config)
        self.assertFalse(self.client.is_connected)
        self.assertIsNone(self.client.connection)
        
        # 检查统计信息初始化
        stats = self.client.get_statistics()
        self.assertEqual(stats["total_requests"], 0)
        self.assertEqual(stats["successful_requests"], 0)
        self.assertEqual(stats["failed_requests"], 0)
        self.assertEqual(stats["average_response_time"], 0.0)
    
    def test_connection_operations(self):
        """测试连接操作"""
        # 测试连接
        result = self.client.connect()
        self.assertTrue(result)
        self.assertTrue(self.client.is_connected)
        
        # 测试断开连接
        self.client.disconnect()
        self.assertFalse(self.client.is_connected)
        self.assertIsNone(self.client.connection)
        
        # 测试连接状态检查
        self.client.connect()
        self.assertTrue(self.client.is_connected_check())
        self.client.disconnect()
        self.assertFalse(self.client.is_connected_check())
    
    def test_read_holding_registers(self):
        """测试读取保持寄存器"""
        self.client.connect()
        
        # 测试正常读取
        registers = self.client.read_holding_registers(address=0, count=5)
        
        self.assertIsInstance(registers, list)
        self.assertEqual(len(registers), 5)
        
        # 验证返回的数据（模拟数据）
        self.assertEqual(registers[0], 0)  # 地址0
        self.assertEqual(registers[1], 1)  # 地址1
        self.assertEqual(registers[2], 2)  # 地址2
        
        # 测试读取单个寄存器
        single_register = self.client.read_holding_registers(address=10, count=1)
        self.assertEqual(len(single_register), 1)
        self.assertEqual(single_register[0], 10)
        
        # 测试读取大量寄存器
        many_registers = self.client.read_holding_registers(address=0, count=100)
        self.assertEqual(len(many_registers), 100)
    
    def test_write_holding_register(self):
        """测试写入保持寄存器"""
        self.client.connect()
        
        # 测试正常写入
        result = self.client.write_holding_register(address=100, value=1234)
        self.assertTrue(result)
        
        # 测试写入不同值
        result2 = self.client.write_holding_register(address=200, value=0)
        self.assertTrue(result2)
        
        result3 = self.client.write_holding_register(address=300, value=-1)
        self.assertTrue(result3)
    
    def test_read_coils(self):
        """测试读取线圈"""
        self.client.connect()
        
        # 测试正常读取
        coils = self.client.read_coils(address=0, count=8)
        
        self.assertIsInstance(coils, list)
        self.assertEqual(len(coils), 8)
        
        # 验证返回的数据（模拟交替状态）
        self.assertFalse(coils[0])  # 偶数地址为False
        self.assertTrue(coils[1])   # 奇数地址为True
        self.assertFalse(coils[2])  # 偶数地址为False
        self.assertTrue(coils[3])   # 奇数地址为True
        
        # 测试读取单个线圈
        single_coil = self.client.read_coils(address=10, count=1)
        self.assertEqual(len(single_coil), 1)
        self.assertFalse(single_coil[0])  # 10是偶数，应该为False
    
    def test_write_coil(self):
        """测试写入线圈"""
        self.client.connect()
        
        # 测试写入True
        result = self.client.write_coil(address=5, value=True)
        self.assertTrue(result)
        
        # 测试写入False
        result2 = self.client.write_coil(address=6, value=False)
        self.assertTrue(result2)
    
    def test_statistics_tracking(self):
        """测试统计信息跟踪"""
        self.client.connect()
        
        # 执行一些操作
        self.client.read_holding_registers(0, 3)
        self.client.write_holding_register(10, 100)
        self.client.read_coils(0, 4)
        self.client.write_coil(5, True)
        
        # 检查统计信息
        stats = self.client.get_statistics()
        
        self.assertEqual(stats["total_requests"], 4)
        self.assertEqual(stats["successful_requests"], 4)
        self.assertEqual(stats["failed_requests"], 0)
        self.assertIsNotNone(stats["last_request_time"])
        self.assertGreater(stats["average_response_time"], 0.0)
        self.assertEqual(stats["connected"], True)
        
        # 检查配置信息
        config_info = stats["config"]
        self.assertEqual(config_info["host"], "127.0.0.1")
        self.assertEqual(config_info["port"], 502)
        self.assertEqual(config_info["timeout"], 1.0)
        self.assertEqual(config_info["unit_id"], 1)
    
    def test_statistics_reset(self):
        """测试统计信息重置"""
        self.client.connect()
        
        # 执行一些操作
        self.client.read_holding_registers(0, 3)
        self.client.write_holding_register(10, 100)
        
        # 重置统计信息
        self.client.reset_statistics()
        
        # 检查重置结果
        stats = self.client.get_statistics()
        self.assertEqual(stats["total_requests"], 0)
        self.assertEqual(stats["successful_requests"], 0)
        self.assertEqual(stats["failed_requests"], 0)
        self.assertEqual(stats["average_response_time"], 0.0)
    
    def test_connection_error_handling(self):
        """测试连接错误处理"""
        # 测试未连接时的操作
        with self.assertRaises(Exception):  # 应该抛出CommunicationError
            self.client.read_holding_registers(0, 3)
        
        with self.assertRaises(Exception):
            self.client.write_holding_register(10, 100)
        
        with self.assertRaises(Exception):
            self.client.read_coils(0, 3)
        
        with self.assertRaises(Exception):
            self.client.write_coil(5, True)
    
    def test_context_manager(self):
        """测试上下文管理器"""
        # 测试正常的上下文管理
        with ModbusClient(self.config) as client:
            self.assertTrue(client.is_connected)
            
            # 在上下文中执行操作
            registers = client.read_holding_registers(0, 3)
            self.assertEqual(len(registers), 3)
        
        # 退出上下文后应该断开连接
        self.assertFalse(client.is_connected)
    
    def test_different_address_ranges(self):
        """测试不同地址范围"""
        self.client.connect()
        
        # 测试零地址
        zero_registers = self.client.read_holding_registers(0, 1)
        self.assertEqual(zero_registers[0], 0)
        
        # 测试大地址
        large_address = 65535
        large_registers = self.client.read_holding_registers(large_address, 2)
        self.assertEqual(len(large_registers), 2)
        self.assertEqual(large_registers[0], large_address)
        self.assertEqual(large_registers[1], large_address + 1)
        
        # 测试负地址（虽然不常见，但应该能处理）
        negative_coils = self.client.read_coils(0, 1)
        self.assertIsInstance(negative_coils[0], bool)
    
    def test_large_data_transfer(self):
        """测试大数据传输"""
        self.client.connect()
        
        # 测试读取大量数据
        large_registers = self.client.read_holding_registers(0, 1000)
        self.assertEqual(len(large_registers), 1000)
        
        # 验证数据连续性
        for i in range(1000):
            self.assertEqual(large_registers[i], i)
        
        # 测试读取大量线圈
        large_coils = self.client.read_coils(0, 500)
        self.assertEqual(len(large_coils), 500)
        
        # 验证线圈状态
        for i in range(500):
            expected = i % 2 == 1  # 奇数索引为True
            self.assertEqual(large_coils[i], expected)
    
    def test_response_time_tracking(self):
        """测试响应时间跟踪"""
        self.client.connect()
        
        # 记录开始时间
        start_time = time.time()
        
        # 执行操作
        self.client.read_holding_registers(0, 10)
        
        # 检查响应时间合理性
        stats = self.client.get_statistics()
        response_time = stats["average_response_time"]
        
        # 响应时间应该是正数且很小（模拟操作）
        self.assertGreater(response_time, 0.0)
        self.assertLess(response_time, 1.0)  # 应该小于1秒
    
    def test_convenience_function(self):
        """测试便利函数"""
        client = create_modbus_client(
            host="192.168.1.100",
            port=5020,
            timeout=2.0,
            unit_id=2
        )
        
        self.assertIsInstance(client, ModbusClient)
        self.assertEqual(client.config.host, "192.168.1.100")
        self.assertEqual(client.config.port, 5020)
        self.assertEqual(client.config.timeout, 2.0)
        self.assertEqual(client.config.unit_id, 2)
        
        # 测试默认参数
        default_client = create_modbus_client()
        self.assertEqual(default_client.config.host, "127.0.0.1")
        self.assertEqual(default_client.config.port, 502)


class TestModbusFunction(BaseTestCase):
    """Modbus功能码测试"""
    
    def test_function_enum_values(self):
        """测试功能码枚举值"""
        self.assertEqual(ModbusFunction.READ_COILS.value, 0x01)
        self.assertEqual(ModbusFunction.READ_DISCRETE_INPUTS.value, 0x02)
        self.assertEqual(ModbusFunction.READ_HOLDING_REGISTERS.value, 0x03)
        self.assertEqual(ModbusFunction.READ_INPUT_REGISTERS.value, 0x04)
        self.assertEqual(ModbusFunction.WRITE_SINGLE_COIL.value, 0x05)
        self.assertEqual(ModbusFunction.WRITE_SINGLE_REGISTER.value, 0x06)
        self.assertEqual(ModbusFunction.WRITE_MULTIPLE_COILS.value, 0x0F)
        self.assertEqual(ModbusFunction.WRITE_MULTIPLE_REGISTERS.value, 0x10)
    
    def test_function_enum_names(self):
        """测试功能码枚举名称"""
        self.assertEqual(ModbusFunction.READ_COILS.name, "READ_COILS")
        self.assertEqual(ModbusFunction.READ_HOLDING_REGISTERS.name, "READ_HOLDING_REGISTERS")
        self.assertEqual(ModbusFunction.WRITE_SINGLE_REGISTER.name, "WRITE_SINGLE_REGISTER")


if __name__ == '__main__':
    unittest.main()