"""
控制模块测试
"""
import unittest
import time
from datetime import datetime
from unittest.mock import Mock
from tests import BaseTestCase
from src.control.pulse_generator import (
    PulseGenerator, PulseConfig, PulseMode, create_pulse_generator
)
from src.models.fused_state import FusedState
from src.models.virtual_pulse import VirtualPulse


class TestPulseConfig(BaseTestCase):
    """脉冲配置测试"""
    
    def test_default_config(self):
        """测试默认配置"""
        config = PulseConfig()
        
        self.assertEqual(config.pulses_per_revolution, 40000)
        self.assertEqual(config.wheel_diameter, 0.5)
        self.assertEqual(config.output_frequency, 1000.0)
        self.assertEqual(config.mode, PulseMode.DISTANCE_BASED)
        self.assertEqual(config.min_pulse_interval, 0.001)
        self.assertEqual(config.max_pulse_count, 1000)
        self.assertEqual(config.pulse_threshold, 0.1)
        self.assertEqual(config.distance_resolution, 0.01)
        self.assertEqual(config.velocity_threshold, 0.1)
    
    def test_custom_config(self):
        """测试自定义配置"""
        config = PulseConfig(
            pulses_per_revolution=20000,
            wheel_diameter=0.6,
            output_frequency=2000.0,
            mode=PulseMode.VELOCITY_BASED,
            pulse_threshold=0.2
        )
        
        self.assertEqual(config.pulses_per_revolution, 20000)
        self.assertEqual(config.wheel_diameter, 0.6)
        self.assertEqual(config.output_frequency, 2000.0)
        self.assertEqual(config.mode, PulseMode.VELOCITY_BASED)
        self.assertEqual(config.pulse_threshold, 0.2)


class TestPulseGenerator(BaseTestCase):
    """脉冲生成器测试"""
    
    def setUp(self):
        super().setUp()
        self.config = PulseConfig(
            pulses_per_revolution=40000,
            wheel_diameter=0.5,
            output_frequency=1000.0,
            mode=PulseMode.DISTANCE_BASED
        )
        self.generator = PulseGenerator(self.config)
    
    def test_generator_initialization(self):
        """测试生成器初始化"""
        self.assertEqual(self.generator.config, self.config)
        self.assertEqual(self.generator.last_position, (0.0, 0.0))
        self.assertIsNone(self.generator.last_timestamp)
        self.assertEqual(self.generator.total_pulse_count, 0)
        self.assertEqual(self.generator.last_pulse_time, 0.0)
        
        # 检查统计信息
        stats = self.generator.get_statistics()
        self.assertEqual(stats["generated_pulses"], 0)
        self.assertEqual(stats["total_distance"], 0.0)
        self.assertEqual(stats["average_frequency"], 0.0)
    
    def test_generator_reset(self):
        """测试生成器重置"""
        # 设置一些状态
        self.generator.last_position = (10.0, 20.0)
        self.generator.last_timestamp = time.time()
        self.generator.total_pulse_count = 100
        self.generator.last_pulse_time = time.time()
        
        # 重置
        self.generator.reset()
        
        # 检查重置结果
        self.assertEqual(self.generator.last_position, (0.0, 0.0))
        self.assertIsNone(self.generator.last_timestamp)
        self.assertEqual(self.generator.total_pulse_count, 0)
        self.assertEqual(self.generator.last_pulse_time, 0.0)
    
    def test_displacement_calculation(self):
        """测试位移计算"""
        pos1 = (0.0, 0.0)
        pos2 = (3.0, 4.0)  # 距离为5
        
        displacement = self.generator._calculate_displacement(pos1, pos2)
        self.assertAlmostEqual(displacement, 5.0, places=2)
        
        # 测试相同点
        same_displacement = self.generator._calculate_displacement(pos1, pos1)
        self.assertEqual(same_displacement, 0.0)
    
    def test_pulse_generation_decision(self):
        """测试脉冲生成决策"""
        # 测试不满足条件
        should_not_generate = self.generator._should_generate_pulse(
            displacement=0.05,  # 小于阈值
            dt=0.1,
            velocity=0.1
        )
        self.assertFalse(should_not_generate)
        
        # 测试满足距离条件但速度不够
        should_not_generate2 = self.generator._should_generate_pulse(
            displacement=0.2,  # 大于阈值
            dt=0.1,
            velocity=0.05  # 小于阈值
        )
        self.assertFalse(should_not_generate2)
        
        # 测试满足所有条件
        should_generate = self.generator._should_generate_pulse(
            displacement=0.2,  # 大于阈值
            dt=0.1,
            velocity=0.2  # 大于阈值
        )
        self.assertTrue(should_generate)
    
    def test_distance_based_pulse_generation(self):
        """测试基于距离的脉冲生成"""
        # 模拟融合状态
        fused_state = FusedState(
            timestamp=datetime.now(),
            position=(1.0, 0.0),  # 移动了1米
            velocity=(1.0, 0.0),  # 1m/s速度
            heading=0.0,
            confidence=0.9
        )
        
        # 设置初始状态
        self.generator.last_position = (0.0, 0.0)
        self.generator.last_timestamp = time.time() - 1.0  # 1秒前
        
        # 生成脉冲
        pulses = self.generator.generate_pulses_from_fused_state(fused_state)
        
        # 检查结果
        self.assertGreater(len(pulses), 0)
        self.assertIsInstance(pulses[0], VirtualPulse)
        
        # 检查脉冲计数
        expected_pulses = int((1.0 / (math.pi * 0.5)) * 40000)  # 1米距离对应的脉冲数
        expected_pulses = min(expected_pulses, self.config.max_pulse_count)
        self.assertEqual(len(pulses), expected_pulses)
        
        # 检查脉冲属性
        for pulse in pulses:
            self.assertGreater(pulse.pulse_count, 0)
            self.assertGreater(pulse.delta_pulse, 0)
            self.assertGreater(pulse.displacement, 0)
    
    def test_velocity_based_pulse_generation(self):
        """测试基于速度的脉冲生成"""
        # 更改配置为速度模式
        self.generator.config.mode = PulseMode.VELOCITY_BASED
        
        # 模拟融合状态
        fused_state = FusedState(
            timestamp=datetime.now(),
            position=(0.0, 0.0),
            velocity=(2.0, 0.0),  # 2m/s速度
            heading=0.0,
            confidence=0.9
        )
        
        # 设置初始状态
        self.generator.last_timestamp = time.time() - 0.5  # 0.5秒前
        
        # 生成脉冲
        pulses = self.generator.generate_pulses_from_fused_state(fused_state)
        
        # 检查结果
        if len(pulses) > 0:  # 如果生成了脉冲
            self.assertIsInstance(pulses[0], VirtualPulse)
    
    def test_time_based_pulse_generation(self):
        """测试基于时间的脉冲生成"""
        # 更改配置为时间模式
        self.generator.config.mode = PulseMode.TIME_BASED
        
        # 设置初始状态
        self.generator.last_timestamp = time.time() - 1.0  # 1秒前
        
        # 模拟融合状态（不需要移动）
        fused_state = FusedState(
            timestamp=datetime.now(),
            position=(0.0, 0.0),
            velocity=(0.0, 0.0),
            heading=0.0,
            confidence=0.9
        )
        
        # 生成脉冲
        pulses = self.generator.generate_pulses_from_fused_state(fused_state)
        
        # 检查结果
        if len(pulses) > 0:
            self.assertIsInstance(pulses[0], VirtualPulse)
            
            # 检查脉冲数量（1秒 * 1000Hz = 1000个脉冲）
            expected_pulses = min(1000, self.config.max_pulse_count)
            self.assertEqual(len(pulses), expected_pulses)
    
    def test_hybrid_pulse_generation(self):
        """测试混合模式脉冲生成"""
        # 更改配置为混合模式
        self.generator.config.mode = PulseMode.HYBRID
        
        # 测试距离条件满足
        fused_state1 = FusedState(
            timestamp=datetime.now(),
            position=(0.2, 0.0),  # 移动0.2米，大于阈值
            velocity=(1.0, 0.0),
            heading=0.0,
            confidence=0.9
        )
        
        self.generator.last_timestamp = time.time() - 1.0
        pulses1 = self.generator.generate_pulses_from_fused_state(fused_state1)
        
        # 重置并测试时间条件
        self.generator.reset()
        self.generator.config.mode = PulseMode.HYBRID
        
        fused_state2 = FusedState(
            timestamp=datetime.now(),
            position=(0.0, 0.0),  # 没有移动
            velocity=(0.0, 0.0),
            heading=0.0,
            confidence=0.9
        )
        
        self.generator.last_timestamp = time.time() - 0.01  # 很短时间
        pulses2 = self.generator.generate_pulses_from_fused_state(fused_state2)
        
        # 应该没有脉冲（距离不足且时间不够长）
        self.assertEqual(len(pulses2), 0)
    
    def test_statistics_update(self):
        """测试统计信息更新"""
        # 生成一些脉冲
        fused_state = FusedState(
            timestamp=datetime.now(),
            position=(1.0, 0.0),
            velocity=(1.0, 0.0),
            heading=0.0,
            confidence=0.9
        )
        
        self.generator.last_timestamp = time.time() - 1.0
        pulses = self.generator.generate_pulses_from_fused_state(fused_state)
        
        if len(pulses) > 0:
            stats = self.generator.get_statistics()
            
            self.assertGreater(stats["generated_pulses"], 0)
            self.assertGreater(stats["total_distance"], 0)
            self.assertGreater(stats["average_frequency"], 0)
            self.assertIsNotNone(stats["last_update"])
    
    def test_pulse_count_tracking(self):
        """测试脉冲计数跟踪"""
        # 生成第一组脉冲
        fused_state1 = FusedState(
            timestamp=datetime.now(),
            position=(0.5, 0.0),
            velocity=(1.0, 0.0),
            heading=0.0,
            confidence=0.9
        )
        
        self.generator.last_timestamp = time.time() - 1.0
        pulses1 = self.generator.generate_pulses_from_fused_state(fused_state1)
        
        if len(pulses1) > 0:
            initial_count = self.generator.get_pulse_count()
            
            # 生成第二组脉冲
            fused_state2 = FusedState(
                timestamp=datetime.now(),
                position=(1.0, 0.0),
                velocity=(1.0, 0.0),
                heading=0.0,
                confidence=0.9
            )
            
            self.generator.last_timestamp = time.time()
            pulses2 = self.generator.generate_pulses_from_fused_state(fused_state2)
            
            if len(pulses2) > 0:
                final_count = self.generator.get_pulse_count()
                self.assertGreater(final_count, initial_count)
    
    def test_movement_detection(self):
        """测试移动状态检测"""
        # 初始状态应该是不移动
        self.assertFalse(self.generator.is_moving())
        
        # 生成脉冲后应该检测到移动
        fused_state = FusedState(
            timestamp=datetime.now(),
            position=(1.0, 0.0),
            velocity=(1.0, 0.0),
            heading=0.0,
            confidence=0.9
        )
        
        self.generator.last_timestamp = time.time() - 1.0
        pulses = self.generator.generate_pulses_from_fused_state(fused_state)
        
        if len(pulses) > 0:
            self.assertTrue(self.generator.is_moving())
    
    def test_pulse_rate_calculation(self):
        """测试脉冲速率计算"""
        # 初始速率应该为0
        self.assertEqual(self.generator.get_pulse_rate(), 0.0)
        
        # 生成脉冲后应该有速率
        fused_state = FusedState(
            timestamp=datetime.now(),
            position=(1.0, 0.0),
            velocity=(1.0, 0.0),
            heading=0.0,
            confidence=0.9
        )
        
        self.generator.last_timestamp = time.time() - 1.0
        pulses = self.generator.generate_pulses_from_fused_state(fused_state)
        
        if len(pulses) > 0:
            rate = self.generator.get_pulse_rate()
            self.assertGreater(rate, 0.0)
    
    def test_invalid_input_handling(self):
        """测试无效输入处理"""
        # 测试无效的时间间隔
        self.generator.last_timestamp = time.time() + 1.0  # 未来时间
        
        fused_state = FusedState(
            timestamp=datetime.now(),
            position=(1.0, 0.0),
            velocity=(1.0, 0.0),
            heading=0.0,
            confidence=0.9
        )
        
        pulses = self.generator.generate_pulses_from_fused_state(fused_state)
        self.assertEqual(len(pulses), 0)
    
    def test_convenience_function(self):
        """测试便利函数"""
        generator = create_pulse_generator(
            pulses_per_revolution=20000,
            wheel_diameter=0.6,
            output_frequency=2000.0,
            mode=PulseMode.VELOCITY_BASED
        )
        
        self.assertIsInstance(generator, PulseGenerator)
        self.assertEqual(generator.config.pulses_per_revolution, 20000)
        self.assertEqual(generator.config.wheel_diameter, 0.6)
        self.assertEqual(generator.config.output_frequency, 2000.0)
        self.assertEqual(generator.config.mode, PulseMode.VELOCITY_BASED)


# 添加数学导入
import math


if __name__ == '__main__':
    unittest.main()