"""
融合引擎模块
统一管理多传感器数据融合，实现GPS、编码器等传感器数据的高精度融合
"""
from typing import Optional, Dict, Any, List, Callable
from dataclasses import dataclass
from enum import Enum
import time
import math
import threading
import queue
import logging

from .kalman_filter import KalmanFilter, KalmanFilterConfig
from .ekf import ExtendedKalmanFilter, EKFConfig
from .coordinate_transform import CoordinateTransform, GPSCoordinate, CoordinatePoint
from ..models.gps_data import GPSData
from ..models.encoder_data import EncoderData
from ..models.fused_state import FusedState
from ..core.exceptions import FusionError, handle_exception
from ..core.config import Config
from ..core.constants import *


class FusionAlgorithm(Enum):
    """融合算法类型"""
    KALMAN_FILTER = "kalman_filter"
    EXTENDED_KALMAN_FILTER = "extended_kalman_filter"
    SIMPLE_KALMAN = "simple_kalman"
    WEIGHTED_AVERAGE = "weighted_average"
    ADAPTIVE_FUSION = "adaptive_fusion"


class SensorStatus(Enum):
    """传感器状态"""
    UNKNOWN = "unknown"
    INITIALIZING = "initializing"
    ACTIVE = "active"
    DEGRADED = "degraded"
    FAILED = "failed"
    DISABLED = "disabled"


@dataclass
class SensorData:
    """传感器数据容器"""
    timestamp: float
    gnss_data: Optional[GPSData] = None
    encoder_data: Optional[EncoderData] = None
    imu_data: Optional[Dict[str, float]] = None  # 惯性测量单元数据
    other_data: Optional[Dict[str, Any]] = None
    
    def has_gnss(self) -> bool:
        """是否有GPS数据"""
        return self.gnss_data is not None and self.gnss_data.is_valid
    
    def has_encoder(self) -> bool:
        """是否有编码器数据"""
        return self.encoder_data is not None and self.encoder_data.is_moving()
    
    def get_age(self) -> float:
        """获取数据年龄(秒)"""
        return time.time() - self.timestamp
    
    def is_fresh(self, max_age: float = 1.0) -> bool:
        """检查数据是否新鲜"""
        return self.get_age() <= max_age


@dataclass
class FusionConfig:
    """融合配置"""
    algorithm: FusionAlgorithm = FusionAlgorithm.KALMAN_FILTER
    dt: float = 0.02  # 融合周期(秒)
    
    # 传感器配置
    gnss_enabled: bool = True
    encoder_enabled: bool = True
    imu_enabled: bool = False
    
    # 数据质量控制
    gnss_max_age: float = 1.0    # GPS数据最大年龄
    encoder_max_age: float = 0.1  # 编码器数据最大年龄
    imu_max_age: float = 0.02     # IMU数据最大年龄
    
    # 融合参数
    gnss_weight: float = 0.8      # GPS权重
    encoder_weight: float = 0.2   # 编码器权重
    position_threshold: float = 100.0  # 位置异常阈值(米)
    velocity_threshold: float = 10.0   # 速度异常阈值(m/s)
    
    # 质量控制
    min_satellites: int = 4       # 最少卫星数
    max_hdop: float = 3.0         # 最大水平精度因子
    rtk_required: bool = False    # 是否需要RTK
    
    # 输出配置
    output_rate: float = 10.0     # 输出频率(Hz)
    debug_output: bool = False    # 是否输出调试信息


class SensorMonitor:
    """传感器状态监控"""
    
    def __init__(self, name: str):
        self.name = name
        self.status = SensorStatus.UNKNOWN
        self.last_update = 0.0
        self.data_count = 0
        self.error_count = 0
        self.last_error = None
        self.quality_score = 0.0
        
    def update_status(self, status: SensorStatus, quality_score: float = 0.0):
        """更新传感器状态"""
        self.status = status
        self.quality_score = quality_score
        self.last_update = time.time()
        
    def record_data(self):
        """记录数据"""
        self.data_count += 1
        self.last_update = time.time()
        
    def record_error(self, error: Exception):
        """记录错误"""
        self.error_count += 1
        self.last_error = str(error)
        
    def is_active(self, max_age: float = 1.0) -> bool:
        """检查传感器是否活跃"""
        return (self.status == SensorStatus.ACTIVE and 
                time.time() - self.last_update <= max_age)
        
    def get_health_score(self) -> float:
        """获取健康分数(0-1)"""
        if self.data_count == 0:
            return 0.0
        
        # 基础分数
        base_score = min(self.data_count / 100.0, 1.0)
        
        # 错误惩罚
        error_penalty = min(self.error_count / self.data_count, 0.5)
        
        # 质量分数
        quality_bonus = self.quality_score * 0.3
        
        return max(0.0, base_score - error_penalty + quality_bonus)


class FusionEngine:
    """多传感器融合引擎"""
    
    def __init__(self, config: FusionConfig, logger: Optional[logging.Logger] = None):
        """
        初始化融合引擎
        
        Args:
            config: 融合配置
            logger: 日志记录器
        """
        self.config = config
        self.logger = logger or logging.getLogger(__name__)
        
        # 融合算法
        self.filter = self._create_filter()
        
        # 传感器监控
        self.gnss_monitor = SensorMonitor("GNSS")
        self.encoder_monitor = SensorMonitor("Encoder")
        self.imu_monitor = SensorMonitor("IMU")
        
        # 数据缓存
        self.data_buffer = []
        self.max_buffer_size = 100
        
        # 融合状态
        self.current_state = None
        self.last_output_time = 0.0
        self.is_running = False
        self.thread_lock = threading.Lock()
        
        # 回调函数
        self.state_callbacks: List[Callable] = []
        self.error_callbacks: List[Callable] = []
        
        # 统计信息
        self.stats = {
            "fusion_count": 0,
            "gnss_count": 0,
            "encoder_count": 0,
            "imu_count": 0,
            "last_fusion_time": 0.0,
            "average_processing_time": 0.0,
        }
        
        self.logger.info("融合引擎初始化完成")
    
    def _create_filter(self):
        """创建融合滤波器"""
        if self.config.algorithm == FusionAlgorithm.KALMAN_FILTER:
            config = KalmanFilterConfig(dt=self.config.dt)
            return KalmanFilter(config)
        elif self.config.algorithm == FusionAlgorithm.EXTENDED_KALMAN_FILTER:
            config = EKFConfig(dt=self.config.dt)
            return ExtendedKalmanFilter(config)
        else:
            # 默认使用卡尔曼滤波器
            config = KalmanFilterConfig(dt=self.config.dt)
            return KalmanFilter(config)
    
    def add_sensor_data(self, sensor_data: SensorData) -> bool:
        """
        添加传感器数据
        
        Args:
            sensor_data: 传感器数据
            
        Returns:
            是否成功添加
        """
        try:
            with self.thread_lock:
                # 验证数据质量
                if not self._validate_sensor_data(sensor_data):
                    return False
                
                # 添加到缓存
                self.data_buffer.append(sensor_data)
                if len(self.data_buffer) > self.max_buffer_size:
                    self.data_buffer.pop(0)
                
                # 更新传感器监控
                self._update_sensor_monitors(sensor_data)
                
                # 立即处理数据
                self._process_data_buffer()
                
                return True
                
        except Exception as e:
            self.logger.error(f"添加传感器数据失败: {e}")
            return False
    
    def _validate_sensor_data(self, sensor_data: SensorData) -> bool:
        """验证传感器数据质量"""
        current_time = time.time()
        
        # 检查GPS数据
        if sensor_data.has_gnss():
            age = sensor_data.get_age()
            if age > self.config.gnss_max_age:
                self.gnss_monitor.record_error(Exception("GPS数据过期"))
                return False
            
            gnss = sensor_data.gnss_data
            try:
                satellite_count = getattr(gnss, 'satellite_count', 0)
                if satellite_count < self.config.min_satellites:
                    self.gnss_monitor.record_error(Exception(f"卫星数不足: {satellite_count}"))
                    return False
                
                hdop = getattr(gnss, 'hdop', 99.0)
                if hdop > self.config.max_hdop:
                    self.gnss_monitor.record_error(Exception(f"HDOP过大: {hdop}"))
                    return False
                
                if self.config.rtk_required and not getattr(gnss, 'is_rtk_fixed', False):
                    self.gnss_monitor.record_error(Exception("需要RTK固定解"))
                    return False
            except AttributeError:
                # 如果对象没有这些属性，跳过检查
                pass
        
        # 检查编码器数据
        if sensor_data.has_encoder():
            age = sensor_data.get_age()
            if age > self.config.encoder_max_age:
                self.encoder_monitor.record_error(Exception("编码器数据过期"))
                return False
            
            # 检查速度合理性
            speed = getattr(sensor_data.encoder_data, 'speed', 0.0)
            if speed > self.config.velocity_threshold:
                self.encoder_monitor.record_error(Exception(f"速度异常: {speed} m/s"))
                return False
        
        return True
    
    def _update_sensor_monitors(self, sensor_data: SensorData):
        """更新传感器监控状态"""
        current_time = time.time()
        
        # GPS监控
        if sensor_data.has_gnss():
            gnss = sensor_data.gnss_data
            self.gnss_monitor.record_data()
            
            # 计算质量分数
            # 计算质量分数
            try:
                satellite_count = getattr(gnss, 'satellite_count', 0)
                hdop = getattr(gnss, 'hdop', 99.0)
                
                quality_score = min(satellite_count / 10.0, 1.0)
                quality_score *= max(0.0, 1.0 - hdop / 10.0)
                if getattr(gnss, 'is_rtk_fixed', False):
                    quality_score = 1.0
            except AttributeError:
                quality_score = 0.5  # 默认质量分数
            
            self.gnss_monitor.update_status(SensorStatus.ACTIVE, quality_score)
        else:
            if current_time - self.gnss_monitor.last_update > self.config.gnss_max_age:
                self.gnss_monitor.update_status(SensorStatus.DEGRADED)
        
        # 编码器监控
        if sensor_data.has_encoder():
            self.encoder_monitor.record_data()
            self.encoder_monitor.update_status(SensorStatus.ACTIVE, 0.8)
        else:
            if current_time - self.encoder_monitor.last_update > self.config.encoder_max_age:
                self.encoder_monitor.update_status(SensorStatus.DEGRADED)
    
    def _process_data_buffer(self):
        """处理数据缓存"""
        if not self.data_buffer:
            return
        
        # 按时间戳排序
        self.data_buffer.sort(key=lambda x: x.timestamp)
        
        # 处理每个数据项
        for sensor_data in self.data_buffer:
            try:
                if self._should_process_data(sensor_data):
                    self._process_single_data(sensor_data)
            except Exception as e:
                self.logger.error(f"处理传感器数据失败: {e}")
                self.gnss_monitor.record_error(e)
                self.encoder_monitor.record_error(e)
        
        # 清空已处理的数据
        self.data_buffer.clear()
    
    def _should_process_data(self, sensor_data: SensorData) -> bool:
        """判断是否应该处理数据"""
        current_time = time.time()
        
        # 检查时间间隔
        time_diff = current_time - self.last_output_time
        min_interval = 1.0 / self.config.output_rate
        
        return time_diff >= min_interval
    
    def _process_single_data(self, sensor_data: SensorData):
        """处理单个传感器数据"""
        start_time = time.time()
        
        try:
            dt = self.config.dt
            fused_state = None
            
            # 使用不同的融合算法
            if self.config.algorithm == FusionAlgorithm.KALMAN_FILTER:
                fused_state = self._process_with_kalman_filter(sensor_data, dt)
            elif self.config.algorithm == FusionAlgorithm.EXTENDED_KALMAN_FILTER:
                fused_state = self._process_with_ekf(sensor_data, dt)
            elif self.config.algorithm == FusionAlgorithm.WEIGHTED_AVERAGE:
                fused_state = self._process_with_weighted_average(sensor_data, dt)
            else:
                fused_state = self._process_with_kalman_filter(sensor_data, dt)
            
            if fused_state:
                self.current_state = fused_state
                self.last_output_time = time.time()
                self.stats["fusion_count"] += 1
                
                # 调用回调函数
                self._notify_state_callbacks(fused_state)
            
            # 更新统计信息
            processing_time = time.time() - start_time
            self._update_stats(processing_time, sensor_data)
            
        except Exception as e:
            raise handle_exception(e, "融合处理")
    
    def _process_with_kalman_filter(self, sensor_data: SensorData, dt: float) -> Optional[FusedState]:
        """使用卡尔曼滤波器处理"""
        try:
            # 处理GPS数据
            if sensor_data.has_gnss():
                result = self.filter.process_gps_measurement(sensor_data.gnss_data, dt)
                self.stats["gnss_count"] += 1
                return self._to_fused_state(result, sensor_data)
            
            # 处理编码器数据
            elif sensor_data.has_encoder():
                # 安全地获取编码器处理方法
                process_encoder = getattr(self.filter, 'process_encoder_measurement', None)
                if process_encoder is not None:
                    try:
                        result = process_encoder(sensor_data.encoder_data, dt)
                        self.stats["encoder_count"] += 1
                        return self._to_fused_state(result, sensor_data)
                    except Exception as e:
                        self.logger.warning(f"编码器处理失败，使用默认处理: {e}")
                        return self._process_encoder_simple(sensor_data, dt)
                else:
                    # 如果滤波器不支持编码器，使用默认处理
                    return self._process_encoder_simple(sensor_data, dt)
            
            return None
        except Exception as e:
            self.logger.error(f"卡尔曼滤波处理失败: {e}")
            return None
    
    def _process_encoder_simple(self, sensor_data: SensorData, dt: float) -> Optional[FusedState]:
        """简单的编码器处理"""
        from datetime import datetime
        
        encoder = sensor_data.encoder_data
        speed = getattr(encoder, 'speed', 0.0)
        velocity = (0.0, speed)  # 假设方向为北向
        
        timestamp = sensor_data.timestamp
        if isinstance(timestamp, (int, float)):
            timestamp = datetime.fromtimestamp(timestamp)
        
        heading = math.atan2(velocity[1], velocity[0]) * 180.0 / math.pi if velocity[0] != 0 or velocity[1] != 0 else 0.0
        
        return FusedState(
            timestamp=timestamp,
            position=(0.0, 0.0),  # 编码器不提供位置信息
            velocity=velocity,
            heading=heading,
            confidence=0.5,
            gnss_available=False,
            encoder_available=True,
            position_covariance=[[1.0, 0.0], [0.0, 1.0]],
            velocity_covariance=[[1.0, 0.0], [0.0, 1.0]],
        )
    
    def _process_with_ekf(self, sensor_data: SensorData, dt: float) -> Optional[FusedState]:
        """使用扩展卡尔曼滤波器处理"""
        try:
            if hasattr(self.filter, 'process_gps_measurement'):
                if sensor_data.has_gnss():
                    result = self.filter.process_gps_measurement(sensor_data.gnss_data, dt)
                    self.stats["gnss_count"] += 1
                    return self._to_fused_state(result, sensor_data)
            
            return self._process_with_kalman_filter(sensor_data, dt)
            
        except Exception as e:
            raise handle_exception(e, "EKF处理")
    
    def _process_with_weighted_average(self, sensor_data: SensorData, dt: float) -> Optional[FusedState]:
        """使用加权平均处理"""
        try:
            position = (0.0, 0.0)
            velocity = (0.0, 0.0)
            confidence = 0.0
            
            total_weight = 0.0
            
            # GPS数据
            if sensor_data.has_gnss():
                gnss = sensor_data.gnss_data
                lat = getattr(gnss, 'latitude', 0.0)
                lon = getattr(gnss, 'longitude', 0.0)
                position = (lat, lon)
                confidence += self.config.gnss_weight
                total_weight += self.config.gnss_weight
            
            # 编码器数据
            if sensor_data.has_encoder():
                encoder = sensor_data.encoder_data
                speed = getattr(encoder, 'speed', 0.0)
                # 假设方向为北向(可根据需要调整)
                velocity = (0.0, speed)
                confidence += self.config.encoder_weight
                total_weight += self.config.encoder_weight
            
            if total_weight > 0:
                confidence /= total_weight
                
                # 创建融合状态
                timestamp = datetime.fromtimestamp(sensor_data.timestamp) if isinstance(sensor_data.timestamp, (int, float)) else sensor_data.timestamp
                
                heading = math.atan2(velocity[1], velocity[0]) * 180.0 / math.pi if velocity[0] != 0 or velocity[1] != 0 else 0.0
                
                return FusedState(
                    timestamp=timestamp,
                    position=position,
                    velocity=velocity,
                    heading=heading,
                    confidence=confidence,
                    gnss_available=sensor_data.has_gnss(),
                    encoder_available=sensor_data.has_encoder(),
                    position_covariance=[[1.0, 0.0], [0.0, 1.0]],
                    velocity_covariance=[[1.0, 0.0], [0.0, 1.0]],
                )
            
            return None
            
        except Exception as e:
            raise handle_exception(e, "加权平均处理")
    
    def _to_fused_state(self, result: Dict[str, Any], sensor_data: SensorData) -> FusedState:
        """转换为融合状态对象"""
        from datetime import datetime
        
        # 解析结果
        position = result.get("position", (0.0, 0.0))
        velocity = result.get("velocity", (0.0, 0.0))
        heading = result.get("heading", 0.0)
        confidence = result.get("confidence", 0.5)
        gnss_available = result.get("gnss_available", False)
        encoder_available = result.get("encoder_available", False)
        position_covariance = result.get("position_covariance", [[1.0, 0.0], [0.0, 1.0]])
        velocity_covariance = result.get("velocity_covariance", [[1.0, 0.0], [0.0, 1.0]])
        
        timestamp = result.get("timestamp", sensor_data.timestamp)
        if isinstance(timestamp, (int, float)):
            timestamp = datetime.fromtimestamp(timestamp)
        
        return FusedState(
            timestamp=timestamp,
            position=position,
            velocity=velocity,
            heading=heading,
            confidence=confidence,
            gnss_available=gnss_available,
            encoder_available=encoder_available,
            position_covariance=position_covariance,
            velocity_covariance=velocity_covariance,
        )
    
    def _update_stats(self, processing_time: float, sensor_data: SensorData):
        """更新统计信息"""
        # 更新平均处理时间
        alpha = 0.1  # 指数移动平均
        if self.stats["average_processing_time"] == 0:
            self.stats["average_processing_time"] = processing_time
        else:
            self.stats["average_processing_time"] = (
                alpha * processing_time + (1 - alpha) * self.stats["average_processing_time"]
            )
        
        self.stats["last_fusion_time"] = time.time()
        
        # 更新传感器计数
        if sensor_data.has_gnss():
            self.stats["gnss_count"] += 1
        if sensor_data.has_encoder():
            self.stats["encoder_count"] += 1
        if sensor_data.imu_data:
            self.stats["imu_count"] += 1
    
    def add_state_callback(self, callback: Callable[[FusedState], None]):
        """添加融合状态回调函数"""
        self.state_callbacks.append(callback)
    
    def add_error_callback(self, callback: Callable[[Exception], None]):
        """添加错误回调函数"""
        self.error_callbacks.append(callback)
    
    def _notify_state_callbacks(self, fused_state: FusedState):
        """通知状态回调函数"""
        for callback in self.state_callbacks:
            try:
                callback(fused_state)
            except Exception as e:
                self.logger.error(f"状态回调函数执行失败: {e}")
    
    def _notify_error_callbacks(self, error: Exception):
        """通知错误回调函数"""
        for callback in self.error_callbacks:
            try:
                callback(error)
            except Exception as e:
                self.logger.error(f"错误回调函数执行失败: {e}")
    
    def get_current_state(self) -> Optional[FusedState]:
        """获取当前融合状态"""
        return self.current_state
    
    def get_sensor_status(self) -> Dict[str, Dict[str, Any]]:
        """获取传感器状态"""
        return {
            "gnss": {
                "status": self.gnss_monitor.status.value,
                "health_score": self.gnss_monitor.get_health_score(),
                "last_update": self.gnss_monitor.last_update,
                "data_count": self.gnss_monitor.data_count,
                "error_count": self.gnss_monitor.error_count,
                "is_active": self.gnss_monitor.is_active(),
            },
            "encoder": {
                "status": self.encoder_monitor.status.value,
                "health_score": self.encoder_monitor.get_health_score(),
                "last_update": self.encoder_monitor.last_update,
                "data_count": self.encoder_monitor.data_count,
                "error_count": self.encoder_monitor.error_count,
                "is_active": self.encoder_monitor.is_active(),
            },
            "imu": {
                "status": self.imu_monitor.status.value,
                "health_score": self.imu_monitor.get_health_score(),
                "last_update": self.imu_monitor.last_update,
                "data_count": self.imu_monitor.data_count,
                "error_count": self.imu_monitor.error_count,
                "is_active": self.imu_monitor.is_active(),
            },
        }
    
    def get_stats(self) -> Dict[str, Any]:
        """获取融合统计信息"""
        return {
            **self.stats,
            "algorithm": self.config.algorithm.value,
            "buffer_size": len(self.data_buffer),
            "is_running": self.is_running,
            "uptime": time.time() - self.start_time if hasattr(self, 'start_time') else 0,
        }
    
    def reset(self):
        """重置融合引擎"""
        with self.thread_lock:
            # 重置滤波器
            if hasattr(self.filter, 'reset'):
                self.filter.reset()
            
            # 清空数据缓存
            self.data_buffer.clear()
            
            # 重置状态
            self.current_state = None
            self.last_output_time = 0.0
            
            # 重置统计信息
            self.stats = {
                "fusion_count": 0,
                "gnss_count": 0,
                "encoder_count": 0,
                "imu_count": 0,
                "last_fusion_time": 0.0,
                "average_processing_time": 0.0,
            }
            
            # 重置传感器监控
            self.gnss_monitor = SensorMonitor("GNSS")
            self.encoder_monitor = SensorMonitor("Encoder")
            self.imu_monitor = SensorMonitor("IMU")
            
            self.logger.info("融合引擎已重置")
    
    def start(self):
        """启动融合引擎"""
        self.is_running = True
        self.start_time = time.time()
        self.logger.info("融合引擎已启动")
    
    def stop(self):
        """停止融合引擎"""
        self.is_running = False
        self.logger.info("融合引擎已停止")
    
    def update_config(self, new_config: FusionConfig):
        """更新融合配置"""
        self.config = new_config
        self.filter = self._create_filter()
        self.logger.info("融合配置已更新")


# 便利函数
def create_fusion_engine(algorithm: FusionAlgorithm = FusionAlgorithm.KALMAN_FILTER,
                        dt: float = 0.02,
                        **kwargs) -> FusionEngine:
    """
    创建融合引擎实例
    
    Args:
        algorithm: 融合算法
        dt: 融合周期
        **kwargs: 其他配置参数
        
    Returns:
        融合引擎实例
    """
    config = FusionConfig(algorithm=algorithm, dt=dt, **kwargs)
    return FusionEngine(config)


# 添加datetime导入
from datetime import datetime