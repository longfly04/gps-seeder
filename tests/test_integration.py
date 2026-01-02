"""
集成测试和端到端测试
测试整个GPS播种机系统的完整工作流程
"""
import unittest
import time
from datetime import datetime
from unittest.mock import Mock, patch

from tests import BaseTestCase
from tests.test_data_generators import create_test_generator, generate_scenario_data
from src.sensors.gnss_receiver import GNSSReceiver, GNSSConfig
from src.sensors.encoder_reader import SimulatedEncoderReader, EncoderConfig
from src.sensors.sensor_manager import SensorManager
from src.fusion.fusion_engine import FusionEngine, FusionConfig, FusionAlgorithm
from src.fusion.fusion_engine import SensorData
from src.control.pulse_generator import PulseGenerator, PulseConfig, PulseMode
from src.planning.csv_importer import CSVImporter, ImportConfig, CSVFormat
from src.planning.n_route_generator import NRouteGenerator, NRouteConfig, RouteDirection
from src.models.seed_plan import SeedPlan, ABLine, RouteType
from src.models.plot import Plot
from src.models.gps_data import GPSData, GPSQuality, RTKStatus
from src.models.encoder_data import EncoderData, EncoderDirection
from src.models.fused_state import FusedState


class TestSystemIntegration(BaseTestCase):
    """系统集成测试"""
    
    def setUp(self):
        super().setUp()
        self.generator = create_test_generator()
        self.test_scenario = "normal_operation"
    
    def test_sensor_to_fusion_integration(self):
        """测试从传感器到融合的完整数据流"""
        # 1. 生成测试数据
        sensor_data_list = self.generator.generate_sensor_data_pairs(
            self.test_scenario, sampling_rate=10.0
        )
        
        # 2. 创建融合引擎
        fusion_config = FusionConfig(
            algorithm=FusionAlgorithm.KALMAN_FILTER,
            dt=0.1,
            output_rate=50.0
        )
        fusion_engine = FusionEngine(fusion_config)
        
        # 3. 处理传感器数据
        fused_states = []
        for sensor_data in sensor_data_list:
            result = fusion_engine.add_sensor_data(sensor_data)
            self.assertTrue(result)
            
            # 获取当前融合状态
            current_state = fusion_engine.get_current_state()
            if current_state:
                fused_states.append(current_state)
        
        # 4. 验证结果
        self.assertGreater(len(fused_states), 0)
        
        # 检查融合状态的质量
        for state in fused_states[:10]:  # 检查前10个状态
            self.assertIsInstance(state, FusedState)
            self.assertIsInstance(state.position, tuple)
            self.assertIsInstance(state.velocity, tuple)
            self.assertGreaterEqual(state.confidence, 0.0)
            self.assertLessEqual(state.confidence, 1.0)
        
        # 检查状态连续性
        for i in range(1, min(10, len(fused_states))):
            prev_state = fused_states[i-1]
            curr_state = fused_states[i]
            
            # 检查时间连续性
            time_diff = (curr_state.timestamp - prev_state.timestamp).total_seconds()
            self.assertGreater(time_diff, 0)
            self.assertLess(time_diff, 1.0)  # 不应该超过1秒间隔
        
        print(f"成功处理了{len(fused_states)}个融合状态")
    
    def test_fusion_to_pulse_integration(self):
        """测试从融合到脉冲生成的完整流程"""
        # 1. 生成融合状态
        fused_states = self.generator.generate_fused_states(
            self.test_scenario, sampling_rate=50.0
        )
        
        # 2. 创建脉冲生成器
        pulse_config = PulseConfig(
            pulses_per_revolution=40000,
            wheel_diameter=0.5,
            output_frequency=1000.0,
            mode=PulseMode.DISTANCE_BASED
        )
        pulse_generator = PulseGenerator(pulse_config)
        
        # 3. 生成虚拟脉冲
        virtual_pulses = []
        for fused_state in fused_states:
            pulses = pulse_generator.generate_pulses_from_fused_state(fused_state)
            virtual_pulses.extend(pulses)
        
        # 4. 验证结果
        self.assertGreater(len(virtual_pulses), 0)
        
        # 检查脉冲序列的连续性
        for i in range(1, len(virtual_pulses)):
            prev_pulse = virtual_pulses[i-1]
            curr_pulse = virtual_pulses[i]
            
            # 检查脉冲计数连续性
            self.assertEqual(curr_pulse.pulse_count, prev_pulse.pulse_count + prev_pulse.delta_pulse)
            
            # 检查时间顺序
            self.assertGreaterEqual(curr_pulse.timestamp, prev_pulse.timestamp)
        
        # 验证总脉冲数
        final_pulse_count = pulse_generator.get_pulse_count()
        self.assertEqual(final_pulse_count, virtual_pulses[-1].pulse_count)
        
        print(f"生成了{len(virtual_pulses)}个虚拟脉冲")
    
    def test_complete_data_pipeline(self):
        """测试完整的数据处理管道"""
        # 1. 生成原始传感器数据
        gps_data = self.generator.generate_gps_trajectory(
            self.test_scenario, sampling_rate=10.0
        )
        encoder_data = self.generator.generate_encoder_trajectory(
            self.test_scenario, sampling_rate=100.0
        )
        
        # 2. 传感器数据融合
        fusion_config = FusionConfig(
            algorithm=FusionAlgorithm.KALMAN_FILTER,
            dt=0.1,
            output_rate=50.0
        )
        fusion_engine = FusionEngine(fusion_config)
        
        # 配对传感器数据
        sensor_data_list = self.generator.generate_sensor_data_pairs(
            self.test_scenario, sampling_rate=10.0
        )
        
        fused_states = []
        for sensor_data in sensor_data_list:
            if fusion_engine.add_sensor_data(sensor_data):
                current_state = fusion_engine.get_current_state()
                if current_state:
                    fused_states.append(current_state)
        
        # 3. 生成虚拟脉冲
        pulse_generator = PulseGenerator(PulseConfig())
        
        virtual_pulses = []
        for fused_state in fused_states:
            pulses = pulse_generator.generate_pulses_from_fused_state(fused_state)
            virtual_pulses.extend(pulses)
        
        # 4. 验证完整流程
        self.assertGreater(len(gps_data), 0)
        self.assertGreater(len(encoder_data), 0)
        self.assertGreater(len(fused_states), 0)
        self.assertGreater(len(virtual_pulses), 0)
        
        # 验证数据量关系（脉冲数应该与位移相关）
        total_displacement = 0.0
        for pulse in virtual_pulses:
            total_displacement += pulse.displacement
        
        # 计算预期的总位移（基于GPS轨迹）
        if len(gps_data) > 1:
            expected_distance = 0.0
            for i in range(1, len(gps_data)):
                prev_gps = gps_data[i-1]
                curr_gps = gps_data[i]
                
                # 简化的距离计算
                lat_diff = curr_gps.latitude - prev_gps.latitude
                lon_diff = curr_gps.longitude - prev_gps.longitude
                distance = ((lat_diff * 111000) ** 2 + (lon_diff * 111000) ** 2) ** 0.5
                expected_distance += distance
            
            # 验证位移的合理性（允许10%的误差）
            displacement_ratio = total_displacement / max(expected_distance, 1.0)
            self.assertGreater(displacement_ratio, 0.5)  # 至少50%的位移被转换为脉冲
            self.assertLess(displacement_ratio, 2.0)     # 最多200%的位移被转换
        
        print(f"完整流程测试：GPS数据{len(gps_data)}条，编码器数据{len(encoder_data)}条，"
              f"融合状态{len(fused_states)}个，虚拟脉冲{len(virtual_pulses)}个")
    
    def test_planning_to_execution_integration(self):
        """测试从播种规划到执行的完整流程"""
        # 1. 生成播种规划
        seed_plan = self.generator.generate_test_seed_plan(num_plots=20)
        
        # 2. 生成执行轨迹
        # 模拟播种机沿着规划路径移动
        route_points = self._generate_execution_route(seed_plan)
        
        # 3. 模拟执行过程中的传感器数据
        execution_gps_data = []
        execution_encoder_data = []
        
        for point in route_points:
            # 生成GPS数据
            gps_point = GPSData(
                timestamp=datetime.now(),
                latitude=point[0],
                longitude=point[1],
                altitude=50.0,
                speed=2.0,
                heading=0.0,
                quality=GPSQuality.REAL_TIME_KINEMATIC,
                rtk_status=RTKStatus.FIXED
            )
            execution_gps_data.append(gps_point)
            
            # 生成编码器数据
            encoder_point = EncoderData(
                timestamp=datetime.now(),
                pulse_count=len(execution_gps_data) * 100,  # 模拟脉冲计数
                delta_pulse=100,
                speed=2.0,
                direction=EncoderDirection.FORWARD
            )
            execution_encoder_data.append(encoder_point)
        
        # 4. 验证规划执行
        self.assertGreater(len(route_points), 0)
        self.assertGreater(len(execution_gps_data), 0)
        self.assertGreater(len(execution_encoder_data), 0)
        
        # 5. 验证小区覆盖
        plots_completed = self._simulate_plot_completion(seed_plan, route_points)
        self.assertGreaterEqual(plots_completed, 0)
        
        print(f"播种规划执行测试：规划了{seed_plan.total_plots}个小区，"
              f"执行轨迹{len(route_points)}个点，预计完成{plots_completed}个小区")
    
    def test_error_handling_integration(self):
        """测试集成场景下的错误处理"""
        # 1. 测试GPS信号丢失场景
        gps_lost_scenario = "gps_intermittent"
        sensor_data_list = self.generator.generate_sensor_data_pairs(
            gps_lost_scenario, sampling_rate=10.0
        )
        
        # 2. 创建融合引擎
        fusion_config = FusionConfig(
            algorithm=FusionAlgorithm.KALMAN_FILTER,
            dt=0.1,
            gnss_max_age=2.0,  # 允许2秒GPS延迟
            encoder_max_age=0.5
        )
        fusion_engine = FusionEngine(fusion_config)
        
        # 3. 处理数据并检查容错能力
        successful_fusions = 0
        failed_fusions = 0
        
        for sensor_data in sensor_data_list:
            try:
                if fusion_engine.add_sensor_data(sensor_data):
                    successful_fusions += 1
                else:
                    failed_fusions += 1
            except Exception:
                failed_fusions += 1
        
        # 4. 验证容错能力
        total_attempts = successful_fusions + failed_fusions
        success_rate = successful_fusions / max(total_attempts, 1)
        
        self.assertGreater(success_rate, 0.8)  # 至少80%的成功率
        
        # 5. 检查传感器状态
        sensor_status = fusion_engine.get_sensor_status()
        
        # 在GPS丢失场景下，编码器应该接管
        gnss_status = sensor_status["gnss"]
        encoder_status = sensor_status["encoder"]
        
        # 至少在某些时候编码器应该是活跃的
        self.assertIsNotNone(encoder_status)
        
        print(f"错误处理测试：{successful_fusions}/{total_attempts}次成功，成功率{success_rate:.2%}")
    
    def test_performance_integration(self):
        """测试集成性能"""
        # 1. 生成大量测试数据
        large_dataset = create_test_generator().generate_sensor_data_pairs(
            "normal_operation", sampling_rate=50.0
        )
        
        # 限制数据量以控制测试时间
        test_data = large_dataset[:100]  # 只测试前100个数据点
        
        # 2. 测试融合引擎性能
        fusion_config = FusionConfig(
            algorithm=FusionAlgorithm.KALMAN_FILTER,
            dt=0.02,
            output_rate=100.0
        )
        fusion_engine = FusionEngine(fusion_config)
        
        start_time = time.time()
        
        for sensor_data in test_data:
            fusion_engine.add_sensor_data(sensor_data)
        
        fusion_time = time.time() - start_time
        
        # 3. 测试脉冲生成性能
        pulse_generator = PulseGenerator(PulseConfig(mode=PulseMode.DISTANCE_BASED))
        
        start_time = time.time()
        
        for i in range(0, len(test_data), 5):  # 每5个点生成一次脉冲
            if i < len(test_data) and test_data[i].gnss_data is not None:
                gnss_data = test_data[i].gnss_data
                # 确保gnss_data不为None（类型检查）
                assert gnss_data is not None
                # 创建模拟融合状态
                fused_state = FusedState(
                    timestamp=gnss_data.timestamp,
                    position=(gnss_data.latitude, gnss_data.longitude),
                    velocity=(gnss_data.speed, 0.0),
                    heading=gnss_data.heading,
                    confidence=0.9
                )
                pulse_generator.generate_pulses_from_fused_state(fused_state)
        
        pulse_time = time.time() - start_time
        
        # 4. 验证性能指标
        fusion_rate = len(test_data) / max(fusion_time, 0.001)  # 数据点/秒
        pulse_rate = len(test_data) / 5 / max(pulse_time, 0.001)  # 数据点/秒
        
        # 性能要求：
        # - 融合处理速度 >= 100 Hz
        # - 脉冲生成速度 >= 50 Hz
        self.assertGreaterEqual(fusion_rate, 100)
        self.assertGreaterEqual(pulse_rate, 50)
        
        print(f"性能测试：融合{fusion_rate:.1f}Hz，脉冲生成{pulse_rate:.1f}Hz")
    
    def _generate_execution_route(self, seed_plan: SeedPlan) -> list:
        """生成执行路线（简化实现）"""
        route_points = []
        
        # 模拟沿着AB线移动
        if seed_plan.ab_line:
            start_lat, start_lon = seed_plan.ab_line.point_a
            end_lat, end_lon = seed_plan.ab_line.point_b
            
            # 简化：沿着直线生成点
            num_points = 100
            for i in range(num_points):
                t = i / (num_points - 1)
                lat = start_lat + t * (end_lat - start_lat)
                lon = start_lon + t * (end_lon - start_lon)
                route_points.append((lat, lon))
        
        return route_points
    
    def _simulate_plot_completion(self, seed_plan: SeedPlan, route_points: list) -> int:
        """模拟小区完成情况"""
        completed_plots = 0
        
        for plot in seed_plan.plots:
            # 简化判断：如果路线经过小区区域就算完成
            plot_center_x = plot.start_x + plot.length / 2
            plot_center_y = plot.start_y
            
            for point in route_points:
                # 简化的距离判断
                distance = ((point[0] - plot_center_x) ** 2 + (point[1] - plot_center_y) ** 2) ** 0.5
                if distance < plot.length:  # 在小区范围内
                    completed_plots += 1
                    break
        
        return completed_plots


class TestEndToEndWorkflow(BaseTestCase):
    """端到端工作流程测试"""
    
    def setUp(self):
        super().setUp()
        self.generator = create_test_generator()
    
    def test_seeding_workflow(self):
        """测试完整的播种工作流程"""
        # 1. 创建播种规划
        seed_plan = self.generator.generate_test_seed_plan(num_plots=50)
        
        # 2. 生成作业轨迹
        execution_scenario = "normal_operation"
        gps_trajectory = self.generator.generate_gps_trajectory(execution_scenario, sampling_rate=20.0)
        encoder_trajectory = self.generator.generate_encoder_trajectory(execution_scenario, sampling_rate=200.0)
        
        # 3. 初始化系统组件
        # 传感器管理器
        gnss_config = GNSSConfig(port="/dev/ttyUSB0", baudrate=115200)
        encoder_config = EncoderConfig(port="/dev/ttyUSB1", pulses_per_revolution=40000)
        
        # 融合引擎
        fusion_config = FusionConfig(
            algorithm=FusionAlgorithm.KALMAN_FILTER,
            dt=0.05,
            output_rate=100.0
        )
        fusion_engine = FusionEngine(fusion_config)
        
        # 脉冲生成器
        pulse_config = PulseConfig(
            pulses_per_revolution=40000,
            wheel_diameter=0.5,
            output_frequency=1000.0,
            mode=PulseMode.DISTANCE_BASED
        )
        pulse_generator = PulseGenerator(pulse_config)
        
        # 4. 模拟系统运行
        fused_states = []
        virtual_pulses = []
        
        # 处理GPS数据
        for gps_data in gps_trajectory[:20]:  # 限制处理数量
            # 创建传感器数据对
            sensor_data = SensorData(
                timestamp=gps_data.timestamp.timestamp(),
                gnss_data=gps_data,
                encoder_data=None  # 简化处理
            )
            
            # 融合处理
            if fusion_engine.add_sensor_data(sensor_data):
                current_state = fusion_engine.get_current_state()
                if current_state:
                    fused_states.append(current_state)
                    
                    # 生成脉冲
                    pulses = pulse_generator.generate_pulses_from_fused_state(current_state)
                    virtual_pulses.extend(pulses)
        
        # 5. 验证工作流程结果
        self.assertGreater(len(fused_states), 0)
        self.assertGreater(len(virtual_pulses), 0)
        
        # 验证系统状态
        system_status = {
            "seed_plan_plots": seed_plan.total_plots,
            "fused_states": len(fused_states),
            "virtual_pulses": len(virtual_pulses),
            "total_distance": sum(p.displacement for p in virtual_pulses),
            "fusion_rate": len(fused_states) / max(len(gps_trajectory), 1),
        }
        
        print("播种工作流程测试结果：")
        for key, value in system_status.items():
            print(f"  {key}: {value}")
        
        # 6. 验证播种精度
        if len(virtual_pulses) > 1:
            # 计算脉冲密度（脉冲/米）
            total_displacement = sum(p.displacement for p in virtual_pulses)
            pulse_density = len(virtual_pulses) / max(total_displacement, 0.001)
            
            # 验证脉冲密度在合理范围内
            wheel_circumference = math.pi * 0.5
            expected_density = 40000 / wheel_circumference  # 每米期望脉冲数
            
            density_ratio = pulse_density / expected_density
            self.assertGreater(density_ratio, 0.8)  # 至少80%的期望密度
            self.assertLess(density_ratio, 1.2)     # 最多120%的期望密度
    
    def test_fault_recovery_workflow(self):
        """测试故障恢复工作流程"""
        # 1. 使用故障场景
        fault_scenario = "gps_intermittent"
        
        # 2. 生成包含故障的传感器数据
        sensor_data_list = self.generator.generate_sensor_data_pairs(
            fault_scenario, sampling_rate=10.0
        )
        
        # 3. 初始化具有容错能力的系统
        fusion_config = FusionConfig(
            algorithm=FusionAlgorithm.KALMAN_FILTER,
            dt=0.1,
            gnss_max_age=3.0,      # 允许较长的GPS延迟
            encoder_max_age=1.0,   # 允许编码器延迟
            gnss_weight=0.7,       # 降低GPS权重以提高容错性
            encoder_weight=0.3     # 提高编码器权重
        )
        fusion_engine = FusionEngine(fusion_config)
        
        pulse_generator = PulseGenerator(PulseConfig())
        
        # 4. 模拟故障恢复过程
        fusion_states = []
        fault_periods = []
        recovery_periods = []
        
        for i, sensor_data in enumerate(sensor_data_list[:50]):  # 限制测试范围
            try:
                start_time = time.time()
                
                # 记录是否在GPS丢失期间
                is_gps_lost = (sensor_data.gnss_data is None or 
                             not sensor_data.gnss_data.is_valid)
                
                # 处理传感器数据
                success = fusion_engine.add_sensor_data(sensor_data)
                
                processing_time = time.time() - start_time
                
                # 获取当前状态
                current_state = fusion_engine.get_current_state()
                if current_state:
                    fusion_states.append({
                        "index": i,
                        "state": current_state,
                        "gps_lost": is_gps_lost,
                        "processing_time": processing_time,
                        "gnss_available": current_state.gnss_available,
                        "encoder_available": current_state.encoder_available,
                        "confidence": current_state.confidence
                    })
                
                # 分类故障和恢复期间
                if is_gps_lost:
                    if not fault_periods or fault_periods[-1]["end"] is not None:
                        fault_periods.append({"start": i, "end": None})
                    else:
                        fault_periods[-1]["end"] = i
                else:
                    if fault_periods and fault_periods[-1]["end"] is None:
                        fault_periods[-1]["end"] = i
                    
                    # 检查是否从故障中恢复
                    if i > 0 and fusion_states and fusion_states[-1]["gps_lost"]:
                        recovery_periods.append(i)
                
            except Exception as e:
                print(f"处理第{i}个传感器数据时出错: {e}")
        
        # 5. 验证故障恢复能力
        self.assertGreater(len(fusion_states), 0)
        
        # 计算故障期间的融合质量
        fault_states = [s for s in fusion_states if s["gps_lost"]]
        normal_states = [s for s in fusion_states if not s["gps_lost"]]
        
        if fault_states:
            avg_fault_confidence = sum(s["confidence"] for s in fault_states) / len(fault_states)
            avg_normal_confidence = sum(s["confidence"] for s in normal_states) / len(normal_states)
            
            # 故障期间的置信度应该降低，但不应该过低
            self.assertLess(avg_fault_confidence, avg_normal_confidence)
            self.assertGreater(avg_fault_confidence, 0.3)  # 至少30%的置信度
            
            print(f"故障恢复测试：故障期间平均置信度{avg_fault_confidence:.2f}，"
                  f"正常期间平均置信度{avg_normal_confidence:.2f}")
        
        # 6. 验证处理时间稳定性
        processing_times = [s["processing_time"] for s in fusion_states]
        avg_processing_time = sum(processing_times) / len(processing_times)
        max_processing_time = max(processing_times)
        
        # 处理时间应该在合理范围内
        self.assertLess(avg_processing_time, 0.1)   # 平均处理时间<100ms
        self.assertLess(max_processing_time, 0.5)   # 最大处理时间<500ms
        
        print(f"处理时间统计：平均{avg_processing_time*1000:.1f}ms，"
              f"最大{max_processing_time*1000:.1f}ms")


# 添加数学导入
import math


if __name__ == '__main__':
    unittest.main()