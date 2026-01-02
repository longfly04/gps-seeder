"""
测试数据生成器
生成各种测试场景的模拟数据
"""
import random
import math
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass

from src.models.gps_data import GPSData, GPSQuality, RTKStatus
from src.models.encoder_data import EncoderData, EncoderDirection
from src.models.fused_state import FusedState
from src.models.plot import Plot, PlotStatus
from src.models.seed_plan import SeedPlan, ABLine, RouteType
from src.models.virtual_pulse import VirtualPulse
from src.fusion.fusion_engine import SensorData


@dataclass
class TestScenario:
    """测试场景配置"""
    name: str
    duration: float  # 持续时间(秒)
    start_position: Tuple[float, float]
    velocity: Tuple[float, float]
    noise_level: float = 0.0
    gps_quality: GPSQuality = GPSQuality.GPS_SPS
    rtk_status: RTKStatus = RTKStatus.NOT_INITIALIZED
    gps_lost_intervals: Optional[List[Tuple[float, float]]] = None  # GPS丢失时间段
    encoder_fault_intervals: Optional[List[Tuple[float, float]]] = None  # 编码器故障时间段
    speed_profile: str = "constant"  # 速度模式: constant, accelerate, decelerate, variable
    
    def __post_init__(self):
        if self.gps_lost_intervals is None:
            self.gps_lost_intervals = []
        if self.encoder_fault_intervals is None:
            self.encoder_fault_intervals = []


class TestDataGenerator:
    """测试数据生成器"""
    
    def __init__(self):
        self.scenarios = self._initialize_scenarios()
    
    def _initialize_scenarios(self) -> Dict[str, TestScenario]:
        """初始化测试场景"""
        return {
            "normal_operation": TestScenario(
                name="正常作业",
                duration=300.0,  # 5分钟
                start_position=(39.9042, 116.4074),
                velocity=(2.0, 0.0),  # 2m/s向北
                noise_level=0.01,
                gps_quality=GPSQuality.REAL_TIME_KINEMATIC,
                rtk_status=RTKStatus.FIXED
            ),
            
            "gps_intermittent": TestScenario(
                name="GPS信号间歇性丢失",
                duration=600.0,  # 10分钟
                start_position=(39.9042, 116.4074),
                velocity=(1.5, 0.5),  # 1.58m/s，45度方向
                noise_level=0.02,
                gps_quality=GPSQuality.GPS_SPS,
                rtk_status=RTKStatus.FLOATING,
                gps_lost_intervals=[
                    (60.0, 90.0),   # 1-1.5分钟丢失
                    (180.0, 210.0), # 3-3.5分钟丢失
                    (420.0, 450.0)  # 7-7.5分钟丢失
                ]
            ),
            
            "encoder_fault": TestScenario(
                name="编码器故障",
                duration=180.0,  # 3分钟
                start_position=(39.9042, 116.4074),
                velocity=(1.0, 0.0),
                noise_level=0.005,
                gps_quality=GPSQuality.REAL_TIME_KINEMATIC,
                rtk_status=RTKStatus.FIXED,
                encoder_fault_intervals=[
                    (45.0, 60.0),   # 编码器故障0.75分钟
                    (120.0, 135.0)  # 编码器故障0.25分钟
                ]
            ),
            
            "high_speed": TestScenario(
                name="高速作业",
                duration=120.0,  # 2分钟
                start_position=(39.9042, 116.4074),
                velocity=(5.0, 0.0),  # 5m/s高速
                noise_level=0.05,
                gps_quality=GPSQuality.DGPS_SPS,
                rtk_status=RTKStatus.FLOATING,
                speed_profile="variable"
            ),
            
            "rtk_fixed": TestScenario(
                name="RTK固定解高精度",
                duration=240.0,  # 4分钟
                start_position=(39.9042, 116.4074),
                velocity=(1.0, 1.0),  # 1.41m/s，对角线移动
                noise_level=0.001,
                gps_quality=GPSQuality.REAL_TIME_KINEMATIC,
                rtk_status=RTKStatus.FIXED
            ),
            
            "emergency_stop": TestScenario(
                name="紧急停止",
                duration=90.0,  # 1.5分钟
                start_position=(39.9042, 116.4074),
                velocity=(3.0, 0.0),
                noise_level=0.02,
                gps_quality=GPSQuality.GPS_SPS,
                rtk_status=RTKStatus.NOT_INITIALIZED,
                speed_profile="accelerate"  # 先加速然后突然停止
            )
        }
    
    def generate_gps_trajectory(self, scenario: str, sampling_rate: float = 10.0) -> List[GPSData]:
        """
        生成GPS轨迹数据
        
        Args:
            scenario: 场景名称
            sampling_rate: 采样频率(Hz)
            
        Returns:
            GPS数据列表
        """
        if scenario not in self.scenarios:
            raise ValueError(f"未知场景: {scenario}")
        
        scenario_config = self.scenarios[scenario]
        dt = 1.0 / sampling_rate
        num_points = int(scenario_config.duration * sampling_rate)
        
        trajectory = []
        current_time = datetime.now()
        current_position = list(scenario_config.start_position)
        current_velocity = list(scenario_config.velocity)
        
        for i in range(num_points):
            timestamp = current_time + timedelta(seconds=i * dt)
            t = i * dt
            
            # 计算位置
            if scenario_config.speed_profile == "constant":
                # 恒定速度
                pass
            elif scenario_config.speed_profile == "accelerate":
                # 加速运动
                acceleration = 0.5  # 0.5 m/s²
                current_velocity[0] += acceleration * dt
            elif scenario_config.speed_profile == "decelerate":
                # 减速运动
                deceleration = -0.5
                current_velocity[0] += deceleration * dt
            elif scenario_config.speed_profile == "variable":
                # 变速运动
                speed_variation = 0.1 * math.sin(2 * math.pi * t / 30.0)  # 30秒周期
                current_velocity[0] *= (1 + speed_variation)
            
            # 更新位置
            for j in range(2):
                current_position[j] += current_velocity[j] * dt
            
            # 添加噪声
            noisy_position = list(current_position)
            for j in range(2):
                noise = random.gauss(0, scenario_config.noise_level)
                noisy_position[j] += noise
            
            # 检查GPS信号是否丢失
            gps_intervals = scenario_config.gps_lost_intervals or []
            is_gps_lost = self._is_in_intervals(t, gps_intervals)
            
            # 创建GPS数据
            if is_gps_lost:
                gps_data = GPSData(
                    timestamp=timestamp,
                    latitude=noisy_position[0],
                    longitude=noisy_position[1],
                    altitude=50.0,
                    speed=math.sqrt(current_velocity[0]**2 + current_velocity[1]**2),
                    heading=math.degrees(math.atan2(current_velocity[1], current_velocity[0])),
                    quality=GPSQuality.INVALID,
                    satellite_count=0,
                    rtk_status=RTKStatus.NOT_INITIALIZED,
                    hdop=99.0,
                    vdop=99.0
                )
            else:
                gps_data = GPSData(
                    timestamp=timestamp,
                    latitude=noisy_position[0],
                    longitude=noisy_position[1],
                    altitude=50.0,
                    speed=math.sqrt(current_velocity[0]**2 + current_velocity[1]**2),
                    heading=math.degrees(math.atan2(current_velocity[1], current_velocity[0])),
                    quality=scenario_config.gps_quality,
                    satellite_count=random.randint(6, 12),
                    rtk_status=scenario_config.rtk_status,
                    hdop=random.uniform(0.8, 2.0),
                    vdop=random.uniform(1.0, 3.0)
                )
            
            trajectory.append(gps_data)
        
        return trajectory
    
    def generate_encoder_trajectory(self, scenario: str, sampling_rate: float = 100.0) -> List[EncoderData]:
        """
        生成编码器轨迹数据
        
        Args:
            scenario: 场景名称
            sampling_rate: 采样频率(Hz)
            
        Returns:
            编码器数据列表
        """
        if scenario not in self.scenarios:
            raise ValueError(f"未知场景: {scenario}")
        
        scenario_config = self.scenarios[scenario]
        dt = 1.0 / sampling_rate
        num_points = int(scenario_config.duration * sampling_rate)
        
        trajectory = []
        current_time = datetime.now()
        pulse_count = 0
        
        for i in range(num_points):
            timestamp = current_time + timedelta(seconds=i * dt)
            t = i * dt
            
            # 计算当前速度
            velocity = list(scenario_config.velocity)
            if scenario_config.speed_profile == "accelerate":
                acceleration = 0.5
                velocity[0] += acceleration * dt * i
            elif scenario_config.speed_profile == "decelerate":
                deceleration = -0.5
                velocity[0] += deceleration * dt * i
            elif scenario_config.speed_profile == "variable":
                speed_variation = 0.1 * math.sin(2 * math.pi * t / 30.0)
                velocity[0] *= (1 + speed_variation)
            
            speed = math.sqrt(velocity[0]**2 + velocity[1]**2)
            
            # 计算脉冲增量
            wheel_diameter = 0.5
            wheel_circumference = math.pi * wheel_diameter
            pulses_per_revolution = 40000
            displacement = speed * dt
            
            if displacement > 0:
                delta_pulse = int((displacement / wheel_circumference) * pulses_per_revolution)
                pulse_count += delta_pulse
            else:
                delta_pulse = 0
            
            # 检查编码器是否故障
            encoder_intervals = scenario_config.encoder_fault_intervals or []
            is_encoder_fault = self._is_in_intervals(t, encoder_intervals)
            
            if is_encoder_fault:
                # 编码器故障时返回零值
                encoder_data = EncoderData(
                    timestamp=timestamp,
                    pulse_count=pulse_count,
                    delta_pulse=0,
                    speed=0.0,
                    direction=EncoderDirection.UNKNOWN,
                    pulses_per_revolution=pulses_per_revolution,
                    wheel_diameter=wheel_diameter
                )
            else:
                # 确定方向
                if velocity[0] > 0.01:
                    direction = EncoderDirection.FORWARD
                elif velocity[0] < -0.01:
                    direction = EncoderDirection.BACKWARD
                else:
                    direction = EncoderDirection.UNKNOWN
                
                encoder_data = EncoderData(
                    timestamp=timestamp,
                    pulse_count=pulse_count,
                    delta_pulse=delta_pulse,
                    speed=abs(speed),
                    direction=direction,
                    pulses_per_revolution=pulses_per_revolution,
                    wheel_diameter=wheel_diameter
                )
            
            trajectory.append(encoder_data)
        
        return trajectory
    
    def generate_sensor_data_pairs(self, scenario: str, sampling_rate: float = 10.0) -> List[SensorData]:
        """
        生成配对的传感器数据
        
        Args:
            scenario: 场景名称
            sampling_rate: 采样频率(Hz)
            
        Returns:
            传感器数据列表
        """
        gps_trajectory = self.generate_gps_trajectory(scenario, sampling_rate)
        encoder_trajectory = self.generate_encoder_trajectory(scenario, sampling_rate * 10)  # 编码器采样率更高
        
        sensor_data_list = []
        
        # 对齐时间戳（使用GPS的时间戳作为基准）
        for gps_data in gps_trajectory:
            # 找到最近的编码器数据
            closest_encoder = None
            min_time_diff = float('inf')
            
            for encoder_data in encoder_trajectory:
                time_diff = abs((gps_data.timestamp - encoder_data.timestamp).total_seconds())
                if time_diff < min_time_diff:
                    min_time_diff = time_diff
                    closest_encoder = encoder_data
            
            # 创建传感器数据对
            sensor_data = SensorData(
                timestamp=gps_data.timestamp.timestamp(),  # 转换为Unix时间戳
                gnss_data=gps_data,
                encoder_data=closest_encoder
            )
            
            sensor_data_list.append(sensor_data)
        
        return sensor_data_list
    
    def generate_fused_states(self, scenario: str, sampling_rate: float = 50.0) -> List[FusedState]:
        """
        生成融合状态数据
        
        Args:
            scenario: 场景名称
            sampling_rate: 采样频率(Hz)
            
        Returns:
            融合状态列表
        """
        sensor_data_list = self.generate_sensor_data_pairs(scenario, sampling_rate)
        fused_states = []
        
        for sensor_data in sensor_data_list:
            # 从GPS和编码器数据计算融合状态
            gnss_available = sensor_data.gnss_data is not None and sensor_data.gnss_data.is_valid
            encoder_available = sensor_data.encoder_data is not None and sensor_data.encoder_data.is_moving()
            
            position = (0.0, 0.0)  # 默认位置
            velocity = (0.0, 0.0)  # 默认速度
            confidence = 0.5  # 默认置信度
            
            if gnss_available and sensor_data.gnss_data is not None:
                gnss = sensor_data.gnss_data
                position = (gnss.latitude, gnss.longitude)
                velocity = (gnss.speed * math.cos(math.radians(gnss.heading)),
                           gnss.speed * math.sin(math.radians(gnss.heading)))
                confidence = 0.9 if gnss.is_rtk_fixed else 0.7
            
            if encoder_available and not gnss_available and sensor_data.encoder_data is not None:
                encoder = sensor_data.encoder_data
                if encoder.direction == EncoderDirection.FORWARD:
                    velocity = (encoder.speed, 0.0)
                elif encoder.direction == EncoderDirection.BACKWARD:
                    velocity = (-encoder.speed, 0.0)
                confidence = 0.6
            
            heading = math.degrees(math.atan2(velocity[1], velocity[0])) if velocity[0] != 0 or velocity[1] != 0 else 0.0
            
            fused_state = FusedState(
                timestamp=sensor_data.gnss_data.timestamp if sensor_data.gnss_data else datetime.now(),
                position=position,
                velocity=velocity,
                heading=heading,
                confidence=confidence,
                gnss_available=gnss_available,
                encoder_available=encoder_available
            )
            
            fused_states.append(fused_state)
        
        return fused_states
    
    def generate_test_plots(self, num_plots: int = 10) -> List[Plot]:
        """生成测试用小区数据"""
        plots = []
        
        for i in range(num_plots):
            plot = Plot(
                plot_id=i + 1,
                start_x=i * 6.0,  # 每个小区间隔6米
                start_y=0.0,
                length=5.0,
                interval=1.0,
                density=random.randint(20, 30),
                seed_type=f"variety_{chr(65 + i % 26)}",  # variety_A, variety_B, ...
                status=PlotStatus.PENDING if i % 3 != 0 else PlotStatus.COMPLETED
            )
            plots.append(plot)
        
        return plots
    
    def generate_test_seed_plan(self, num_plots: int = 20) -> SeedPlan:
        """生成测试用播种计划"""
        plan = SeedPlan(
            plan_id="test_plan_001",
            name="测试播种计划",
            description="自动生成的测试播种计划",
            route_type=RouteType.N_TYPE
        )
        
        # 添加AB线
        plan.ab_line = ABLine(
            point_a=(39.9042, 116.4074),
            point_b=(39.9142, 116.4074),  # 向北1000米
            heading=0.0
        )
        
        # 添加小区
        plots = self.generate_test_plots(num_plots)
        for plot in plots:
            plan.add_plot(plot)
        
        return plan
    
    def generate_virtual_pulses(self, scenario: str, sampling_rate: float = 1000.0) -> List[VirtualPulse]:
        """
        生成虚拟脉冲数据
        
        Args:
            scenario: 场景名称
            sampling_rate: 脉冲生成频率(Hz)
            
        Returns:
            虚拟脉冲列表
        """
        fused_states = self.generate_fused_states(scenario, 50.0)  # 融合状态50Hz
        virtual_pulses = []
        
        total_pulse_count = 0
        
        for i, fused_state in enumerate(fused_states):
            if i == 0:
                continue
            
            prev_state = fused_states[i - 1]
            dt = (fused_state.timestamp - prev_state.timestamp).total_seconds()
            
            if dt <= 0:
                continue
            
            # 计算位移
            dx = fused_state.position[0] - prev_state.position[0]
            dy = fused_state.position[1] - prev_state.position[1]
            displacement = math.sqrt(dx*dx + dy*dy)
            
            if displacement > 0.001:  # 最小位移阈值
                # 计算脉冲数
                wheel_diameter = 0.5
                wheel_circumference = math.pi * wheel_diameter
                pulses_per_revolution = 40000
                
                pulse_count = int((displacement / wheel_circumference) * pulses_per_revolution)
                
                if pulse_count > 0:
                    for j in range(pulse_count):
                        total_pulse_count += 1
                        
                        virtual_pulse = VirtualPulse(
                            timestamp=fused_state.timestamp,
                            pulse_count=total_pulse_count,
                            delta_pulse=1,
                            displacement=displacement / pulse_count,
                            pulses_per_revolution=pulses_per_revolution,
                            wheel_diameter=wheel_diameter
                        )
                        
                        virtual_pulses.append(virtual_pulse)
        
        return virtual_pulses
    
    def _is_in_intervals(self, time_point: float, intervals: List[Tuple[float, float]]) -> bool:
        """检查时间点是否在指定区间内"""
        for start, end in intervals:
            if start <= time_point <= end:
                return True
        return False
    
    def get_available_scenarios(self) -> List[str]:
        """获取可用的测试场景"""
        return list(self.scenarios.keys())
    
    def get_scenario_info(self, scenario: str) -> Dict[str, Any]:
        """获取场景信息"""
        if scenario not in self.scenarios:
            return {}
        
        config = self.scenarios[scenario]
        return {
            "name": config.name,
            "duration": config.duration,
            "start_position": config.start_position,
            "velocity": config.velocity,
            "noise_level": config.noise_level,
            "gps_quality": config.gps_quality.value,
            "rtk_status": config.rtk_status.value,
            "gps_lost_intervals": config.gps_lost_intervals,
            "encoder_fault_intervals": config.encoder_fault_intervals,
            "speed_profile": config.speed_profile
        }
    
    def create_custom_scenario(self, name: str, **kwargs) -> TestScenario:
        """创建自定义测试场景"""
        default_config = TestScenario(
            name=name,
            duration=300.0,
            start_position=(39.9042, 116.4074),
            velocity=(1.0, 0.0),
            noise_level=0.01,
            gps_quality=GPSQuality.GPS_SPS,
            rtk_status=RTKStatus.NOT_INITIALIZED
        )
        
        # 更新配置
        for key, value in kwargs.items():
            if hasattr(default_config, key):
                setattr(default_config, key, value)
        
        # 添加到场景列表
        self.scenarios[name] = default_config
        
        return default_config


# 便利函数
def create_test_generator() -> TestDataGenerator:
    """创建测试数据生成器实例"""
    return TestDataGenerator()


def generate_scenario_data(scenario: str, data_type: str = "all", **kwargs) -> Any:
    """
    便利函数：生成指定场景的测试数据
    
    Args:
        scenario: 场景名称
        data_type: 数据类型 ("gps", "encoder", "fused", "virtual", "all")
        **kwargs: 其他参数（sampling_rate等）
        
    Returns:
        生成的测试数据
    """
    generator = create_test_generator()
    sampling_rate = kwargs.get("sampling_rate", 10.0)
    
    if data_type == "gps":
        return generator.generate_gps_trajectory(scenario, sampling_rate)
    elif data_type == "encoder":
        return generator.generate_encoder_trajectory(scenario, sampling_rate * 10)
    elif data_type == "fused":
        return generator.generate_fused_states(scenario, sampling_rate)
    elif data_type == "virtual":
        return generator.generate_virtual_pulses(scenario, sampling_rate)
    elif data_type == "all":
        return {
            "gps": generator.generate_gps_trajectory(scenario, sampling_rate),
            "encoder": generator.generate_encoder_trajectory(scenario, sampling_rate * 10),
            "fused": generator.generate_fused_states(scenario, sampling_rate),
            "virtual": generator.generate_virtual_pulses(scenario, sampling_rate)
        }
    else:
        raise ValueError(f"未知数据类型: {data_type}")


def get_test_scenarios() -> List[str]:
    """获取所有可用测试场景"""
    generator = create_test_generator()
    return generator.get_available_scenarios()


def create_performance_test_data(duration: float = 3600.0, sampling_rate: float = 100.0) -> Dict[str, Any]:
    """
    创建性能测试数据
    
    Args:
        duration: 持续时间(秒)
        sampling_rate: 采样频率(Hz)
        
    Returns:
        性能测试数据集
    """
    generator = create_test_generator()
    
    # 创建长时间运行场景
    performance_scenario = TestScenario(
        name="performance_test",
        duration=duration,
        start_position=(39.9042, 116.4074),
        velocity=(2.0, 0.0),
        noise_level=0.01,
        gps_quality=GPSQuality.REAL_TIME_KINEMATIC,
        rtk_status=RTKStatus.FIXED
    )
    
    generator.scenarios["performance_test"] = performance_scenario
    
    return {
        "gps_data": generator.generate_gps_trajectory("performance_test", sampling_rate),
        "encoder_data": generator.generate_encoder_trajectory("performance_test", sampling_rate * 10),
        "fused_states": generator.generate_fused_states("performance_test", sampling_rate),
        "virtual_pulses": generator.generate_virtual_pulses("performance_test", sampling_rate),
        "test_plots": generator.generate_test_plots(100),
        "seed_plan": generator.generate_test_seed_plan(200)
    }