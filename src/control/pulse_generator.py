"""
虚拟脉冲生成器模块
"""
import time
import math
from typing import Optional, Dict, Any, List
from dataclasses import dataclass
from enum import Enum

from datetime import datetime
from ..models.fused_state import FusedState
from ..models.virtual_pulse import VirtualPulse
from ..models.encoder_data import EncoderDirection
from ..core.exceptions import ControlError, handle_exception


class PulseMode(Enum):
    """脉冲生成模式"""
    DISTANCE_BASED = "distance_based"  # 基于距离
    VELOCITY_BASED = "velocity_based"  # 基于速度
    TIME_BASED = "time_based"          # 基于时间
    HYBRID = "hybrid"                  # 混合模式


@dataclass
class PulseConfig:
    """脉冲配置"""
    pulses_per_revolution: int = 40000  # 每圈脉冲数
    wheel_diameter: float = 0.5         # 轮径(米)
    output_frequency: float = 1000.0    # 输出频率(Hz)
    mode: PulseMode = PulseMode.DISTANCE_BASED
    
    # 控制参数
    min_pulse_interval: float = 0.001   # 最小脉冲间隔(秒)
    max_pulse_count: int = 1000         # 最大脉冲数
    pulse_threshold: float = 0.1        # 脉冲阈值(米)
    
    # 精度参数
    distance_resolution: float = 0.01   # 距离分辨率(米)
    velocity_threshold: float = 0.1     # 速度阈值(m/s)


class PulseGenerator:
    """虚拟脉冲生成器"""
    
    def __init__(self, config: PulseConfig):
        """
        初始化脉冲生成器
        
        Args:
            config: 脉冲配置
        """
        self.config = config
        
        # 状态变量
        self.last_position = (0.0, 0.0)
        self.last_timestamp = None
        self.total_pulse_count = 0
        self.last_pulse_time = 0.0
        
        # 统计信息
        self.stats = {
            "generated_pulses": 0,
            "total_distance": 0.0,
            "average_frequency": 0.0,
            "last_update": time.time(),
            "running_time": 0.0,
        }
        
        self.logger = None  # 可选日志记录器
    
    def set_logger(self, logger):
        """设置日志记录器"""
        self.logger = logger
    
    def reset(self):
        """重置脉冲生成器"""
        self.last_position = (0.0, 0.0)
        self.last_timestamp = None
        self.total_pulse_count = 0
        self.last_pulse_time = 0.0
        
        # 重置统计信息
        self.stats = {
            "generated_pulses": 0,
            "total_distance": 0.0,
            "average_frequency": 0.0,
            "last_update": time.time(),
            "running_time": 0.0,
        }
        
        if self.logger:
            self.logger.info("脉冲生成器已重置")
    
    def generate_pulses_from_fused_state(self, fused_state: FusedState) -> List[VirtualPulse]:
        """
        从融合状态生成虚拟脉冲
        
        Args:
            fused_state: 融合状态
            
        Returns:
            虚拟脉冲列表
        """
        try:
            if not isinstance(fused_state, FusedState):
                raise ValueError("输入必须是FusedState对象")
            
            current_time = time.time()
            current_position = fused_state.position
            
            # 初始化状态
            if self.last_timestamp is None:
                self.last_timestamp = current_time
                self.last_position = current_position
                return []
            
            # 计算时间和位移
            dt = current_time - self.last_timestamp
            if dt <= 0:
                return []
            
            # 计算位移
            displacement = self._calculate_displacement(self.last_position, current_position)
            
            # 检查是否满足脉冲生成条件
            if not self._should_generate_pulse(displacement, dt, fused_state.speed):
                return []
            
            # 根据模式生成脉冲
            if self.config.mode == PulseMode.DISTANCE_BASED:
                return self._generate_distance_based_pulses(displacement, dt, current_time)
            elif self.config.mode == PulseMode.VELOCITY_BASED:
                return self._generate_velocity_based_pulses(fused_state.speed, dt, current_time)
            elif self.config.mode == PulseMode.TIME_BASED:
                return self._generate_time_based_pulses(dt, current_time)
            else:  # HYBRID
                return self._generate_hybrid_pulses(displacement, fused_state.speed, dt, current_time)
            
        except Exception as e:
            if self.logger:
                self.logger.error(f"脉冲生成失败: {e}")
            raise handle_exception(e, "脉冲生成")
    
    def _calculate_displacement(self, pos1: tuple, pos2: tuple) -> float:
        """计算两点间的位移"""
        dx = pos2[0] - pos1[0]
        dy = pos2[1] - pos1[1]
        return math.sqrt(dx*dx + dy*dy)
    
    def _should_generate_pulse(self, displacement: float, dt: float, velocity: float) -> bool:
        """检查是否应该生成脉冲"""
        # 距离阈值检查
        if displacement < self.config.pulse_threshold:
            return False
        
        # 速度阈值检查
        if abs(velocity) < self.config.velocity_threshold:
            return False
        
        # 时间间隔检查
        if dt < self.config.min_pulse_interval:
            return False
        
        return True
    
    def _generate_distance_based_pulses(self, displacement: float, dt: float, current_time: float) -> List[VirtualPulse]:
        """基于距离生成脉冲"""
        pulses = []
        
        # 检查无效值
        if not math.isfinite(displacement) or displacement <= 0:
            return pulses
        
        # 计算需要的脉冲数
        wheel_circumference = math.pi * self.config.wheel_diameter
        if wheel_circumference <= 0 or not math.isfinite(wheel_circumference):
            return pulses
            
        pulses_needed = int((displacement / wheel_circumference) * self.config.pulses_per_revolution)
        
        # 限制脉冲数
        pulses_needed = min(pulses_needed, self.config.max_pulse_count)
        
        if pulses_needed > 0:
            # 计算每脉冲的时间间隔
            time_per_pulse = dt / pulses_needed
            
            for i in range(pulses_needed):
                pulse_time = current_time - dt + (i + 1) * time_per_pulse
                
                pulse = VirtualPulse(
                    timestamp=datetime.now(),  # 使用当前时间作为时间戳
                    pulse_count=self.total_pulse_count + i + 1,
                    delta_pulse=1,
                    displacement=displacement / pulses_needed
                )
                pulses.append(pulse)
            
            # 更新状态
            self.total_pulse_count += pulses_needed
            self.last_position = (self.last_position[0] + displacement, self.last_position[1] + displacement)
            self.last_timestamp = current_time
            self.last_pulse_time = current_time
            
            # 更新统计信息
            self._update_stats(len(pulses), displacement)
            
            if self.logger:
                self.logger.debug(f"生成了{len(pulses)}个距离基脉冲，位移: {displacement:.3f}m")
        
        return pulses
    
    def _generate_velocity_based_pulses(self, velocity: float, dt: float, current_time: float) -> List[VirtualPulse]:
        """基于速度生成脉冲"""
        pulses = []
        
        # 计算位移
        displacement = abs(velocity) * dt
        
        # 基于距离计算脉冲
        wheel_circumference = math.pi * self.config.wheel_diameter
        pulses_needed = int((displacement / wheel_circumference) * self.config.pulses_per_revolution)
        pulses_needed = min(pulses_needed, self.config.max_pulse_count)
        
        if pulses_needed > 0:
            time_per_pulse = dt / pulses_needed
            
            for i in range(pulses_needed):
                pulse_time = current_time - dt + (i + 1) * time_per_pulse
                
                pulse = VirtualPulse(
                    timestamp=datetime.now(),
                    pulse_count=self.total_pulse_count + i + 1,
                    delta_pulse=1,
                    displacement=displacement / pulses_needed
                )
                pulses.append(pulse)
            
            self.total_pulse_count += pulses_needed
            self.last_timestamp = current_time
            self.last_pulse_time = current_time
            self._update_stats(len(pulses), displacement)
        
        return pulses
    
    def _generate_time_based_pulses(self, dt: float, current_time: float) -> List[VirtualPulse]:
        """基于时间生成脉冲"""
        pulses = []
        
        # 计算基于输出频率的脉冲数
        expected_pulses = int(dt * self.config.output_frequency)
        pulses_needed = min(expected_pulses, self.config.max_pulse_count)
        
        if pulses_needed > 0:
            time_per_pulse = dt / pulses_needed
            
            # 计算对应的位移
            wheel_circumference = math.pi * self.config.wheel_diameter
            displacement_per_pulse = wheel_circumference / self.config.pulses_per_revolution
            
            for i in range(pulses_needed):
                pulse_time = current_time - dt + (i + 1) * time_per_pulse
                
                pulse = VirtualPulse(
                    timestamp=datetime.now(),
                    pulse_count=self.total_pulse_count + i + 1,
                    delta_pulse=1,
                    displacement=displacement_per_pulse
                )
                pulses.append(pulse)
            
            self.total_pulse_count += pulses_needed
            self.last_timestamp = current_time
            self.last_pulse_time = current_time
            self._update_stats(len(pulses), pulses_needed * displacement_per_pulse)
        
        return pulses
    
    def _generate_hybrid_pulses(self, displacement: float, velocity: float, dt: float, current_time: float) -> List[VirtualPulse]:
        """混合模式生成脉冲"""
        # 先检查距离条件
        if displacement >= self.config.pulse_threshold:
            return self._generate_distance_based_pulses(displacement, dt, current_time)
        elif dt >= 1.0 / self.config.output_frequency:
            # 时间条件满足，生成时间基脉冲
            return self._generate_time_based_pulses(dt, current_time)
        else:
            return []
    
    def _update_stats(self, pulse_count: float, displacement: float):
        """更新统计信息"""
        current_time = time.time()
        
        # 更新统计信息
        self.stats["generated_pulses"] += pulse_count
        self.stats["total_distance"] += displacement
        self.stats["last_update"] = current_time
        self.stats["running_time"] = current_time - self.stats.get("start_time", current_time)
        
        # 计算平均频率
        if self.stats["running_time"] > 0:
            self.stats["average_frequency"] = self.stats["generated_pulses"] / self.stats["running_time"]
    
    def get_pulse_count(self) -> int:
        """获取当前脉冲计数"""
        return self.total_pulse_count
    
    def get_statistics(self) -> Dict[str, Any]:
        """获取统计信息"""
        return {
            **self.stats,
            "current_config": {
                "pulses_per_revolution": self.config.pulses_per_revolution,
                "wheel_diameter": self.config.wheel_diameter,
                "output_frequency": self.config.output_frequency,
                "mode": self.config.mode.value,
            },
            "last_position": self.last_position,
            "last_pulse_time": self.last_pulse_time,
        }
    
    def is_moving(self) -> bool:
        """检查是否在移动"""
        current_time = time.time()
        if self.last_pulse_time and current_time - self.last_pulse_time < 1.0:
            return True
        return False
    
    def get_pulse_rate(self) -> float:
        """获取当前脉冲速率(Hz)"""
        current_time = time.time()
        if self.last_pulse_time and current_time - self.last_pulse_time > 0:
            return 1.0 / (current_time - self.last_pulse_time)
        return 0.0


# 便利函数
def create_pulse_generator(pulses_per_revolution: int = 40000,
                          wheel_diameter: float = 0.5,
                          output_frequency: float = 1000.0,
                          mode: PulseMode = PulseMode.DISTANCE_BASED,
                          **kwargs) -> PulseGenerator:
    """
    创建脉冲生成器实例
    
    Args:
        pulses_per_revolution: 每圈脉冲数
        wheel_diameter: 轮径(米)
        output_frequency: 输出频率(Hz)
        mode: 生成模式
        **kwargs: 其他配置参数
        
    Returns:
        脉冲生成器实例
    """
    config = PulseConfig(
        pulses_per_revolution=pulses_per_revolution,
        wheel_diameter=wheel_diameter,
        output_frequency=output_frequency,
        mode=mode,
        **kwargs
    )
    return PulseGenerator(config)