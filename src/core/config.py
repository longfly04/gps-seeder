"""
配置管理模块
"""
import os
import yaml
import logging
from typing import Dict, Any, Optional, Union
from dataclasses import dataclass, field
from pathlib import Path

from .exceptions import ConfigurationError, handle_exception
from .constants import *


@dataclass
class GPSConfig:
    """GPS配置"""
    port: str = "/dev/ttyUSB0"
    baudrate: int = GPS_DEFAULT_BAUDRATE
    timeout: float = GPS_DEFAULT_TIMEOUT
    update_frequency: float = GPS_UPDATE_FREQUENCY
    min_satellites: int = GPS_MIN_SATELLITES
    max_hdop: float = GPS_MAX_HDOP
    rtk_timeout: float = GPS_RTK_TIMEOUT
    signal_loss_threshold: float = GPS_SIGNAL_LOSS_THRESHOLD
    enable_rtk: bool = True
    rtcm_server: str = ""
    rtcm_port: int = 2101


@dataclass
class EncoderConfig:
    """编码器配置"""
    port: str = "/dev/ttyUSB1"
    pulses_per_revolution: int = ENCODER_DEFAULT_PULSES_PER_REVOLUTION
    wheel_diameter: float = ENCODER_DEFAULT_WHEEL_DIAMETER
    min_update_frequency: float = ENCODER_MIN_UPDATE_FREQUENCY
    direction_threshold: float = ENCODER_DIRECTION_THRESHOLD
    enable_direction_detection: bool = True


@dataclass
class FusionConfig:
    """融合算法配置"""
    method: str = "kalman"  # kalman, ekf, simple
    process_noise: float = FUSION_DEFAULT_PROCESS_NOISE
    measurement_noise: float = FUSION_DEFAULT_MEASUREMENT_NOISE
    initial_uncertainty: float = FUSION_DEFAULT_INITIAL_UNCERTAINTY
    prediction_timeout: float = FUSION_PREDICTION_TIMEOUT
    min_confidence: float = FUSION_MIN_CONFIDENCE
    enable_gnss_weighting: bool = True
    enable_encoder_weighting: bool = True


@dataclass
class SeedingConfig:
    """播种配置"""
    default_plot_length: float = DEFAULT_PLOT_LENGTH
    default_plot_interval: float = DEFAULT_PLOT_INTERVAL
    default_seed_density: int = DEFAULT_SEED_DENSITY
    min_plot_length: float = MIN_PLOT_LENGTH
    max_plot_length: float = MAX_PLOT_LENGTH
    min_plot_interval: float = MIN_PLOT_INTERVAL
    max_plot_interval: float = MAX_PLOT_INTERVAL
    min_seed_density: int = MIN_SEED_DENSITY
    max_seed_density: int = MAX_SEED_DENSITY
    route_tolerance: float = ROUTE_TOLERANCE
    lookahead_distance: float = ROUTE_LOOKAHEAD_DISTANCE


@dataclass
class SeederConfig:
    """排种器配置"""
    switch_count: int = SEEDER_SWITCH_COUNT
    default_switch_duration: float = SEEDER_DEFAULT_SWITCH_DURATION
    motor_max_speed: float = SEEDER_MOTOR_MAX_SPEED
    motor_min_speed: float = SEEDER_MOTOR_MIN_SPEED
    motor_acceleration: float = SEEDER_MOTOR_ACCELERATION
    motor_deceleration: float = SEEDER_MOTOR_DECELERATION
    pulse_generation_frequency: float = PULSE_GENERATION_FREQUENCY
    pulse_tolerance: float = PULSE_TOLERANCE


@dataclass
class CommunicationConfig:
    """通信配置"""
    modbus_host: str = "192.168.1.100"
    modbus_port: int = MODBUS_DEFAULT_PORT
    modbus_timeout: float = MODBUS_DEFAULT_TIMEOUT
    modbus_max_retries: int = MODBUS_MAX_RETRIES
    response_timeout: float = MODBUS_RESPONSE_TIMEOUT
    enable_tcp: bool = True
    enable_rtu: bool = False
    rtu_port: str = "/dev/ttyRS485"
    rtu_baudrate: int = 19200


@dataclass
class LoggingConfig:
    """日志配置"""
    level: str = LOG_DEFAULT_LEVEL
    database_path: str = LOG_DATABASE_PATH
    max_file_size: int = LOG_MAX_FILE_SIZE
    backup_count: int = LOG_BACKUP_COUNT
    retention_days: int = LOG_RETENTION_DAYS
    enable_database: bool = True
    enable_file: bool = True
    console_output: bool = True
    debug_mode: bool = DEBUG_MODE
    debug_level: str = DEBUG_LEVEL
    log_sensor_data: bool = DEBUG_LOG_SENSOR_DATA
    log_fusion_data: bool = DEBUG_LOG_FUSION_DATA
    log_control_commands: bool = DEBUG_LOG_CONTROL_COMMANDS
    log_performance: bool = DEBUG_LOG_PERFORMANCE


@dataclass
class UIConfig:
    """用户界面配置"""
    update_frequency: float = UI_UPDATE_FREQUENCY
    map_zoom_min: float = UI_MAP_ZOOM_MIN
    map_zoom_max: float = UI_MAP_ZOOM_MAX
    map_default_zoom: float = UI_MAP_DEFAULT_ZOOM
    chart_update_interval: float = UI_CHART_UPDATE_INTERVAL
    language: str = "zh-CN"
    theme: str = "light"
    enable_fullscreen: bool = False
    window_width: int = 1200
    window_height: int = 800


@dataclass
class SystemConfig:
    """系统配置"""
    name: str = SYSTEM_NAME
    version: str = SYSTEM_VERSION
    description: str = SYSTEM_DESCRIPTION
    debug_mode: bool = DEBUG_MODE
    position_update_frequency: float = POSITION_UPDATE_FREQUENCY
    control_response_time: float = CONTROL_RESPONSE_TIME
    position_accuracy: float = POSITION_ACCURACY
    seed_spacing_accuracy: float = SEED_SPACING_ACCURACY
    seeding_depth_accuracy: float = SEEDING_DEPTH_ACCURACY
    max_threads: int = 4
    cache_size_limit: int = CACHE_SIZE_LIMIT
    cache_timeout: int = CACHE_TIMEOUT


@dataclass
class Config:
    """系统配置总类"""
    system: SystemConfig = field(default_factory=SystemConfig)
    gps: GPSConfig = field(default_factory=GPSConfig)
    encoder: EncoderConfig = field(default_factory=EncoderConfig)
    fusion: FusionConfig = field(default_factory=FusionConfig)
    seeding: SeedingConfig = field(default_factory=SeedingConfig)
    seeder: SeederConfig = field(default_factory=SeederConfig)
    communication: CommunicationConfig = field(default_factory=CommunicationConfig)
    logging: LoggingConfig = field(default_factory=LoggingConfig)
    ui: UIConfig = field(default_factory=UIConfig)
    
    # 文件路径
    config_path: str = CONFIG_PATH
    data_path: str = DATA_PATH
    plans_path: str = PLANS_PATH
    logs_path: str = LOGS_PATH
    export_path: str = EXPORT_PATH
    
    def __post_init__(self):
        """初始化后处理"""
        self._create_directories()
    
    def _create_directories(self):
        """创建必要的目录"""
        directories = [
            self.config_path,
            self.data_path,
            self.plans_path,
            self.logs_path,
            self.export_path
        ]
        
        for directory in directories:
            Path(directory).mkdir(parents=True, exist_ok=True)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "system": self.system.__dict__,
            "gps": self.gps.__dict__,
            "encoder": self.encoder.__dict__,
            "fusion": self.fusion.__dict__,
            "seeding": self.seeding.__dict__,
            "seeder": self.seeder.__dict__,
            "communication": self.communication.__dict__,
            "logging": self.logging.__dict__,
            "ui": self.ui.__dict__,
            "config_path": self.config_path,
            "data_path": self.data_path,
            "plans_path": self.plans_path,
            "logs_path": self.logs_path,
            "export_path": self.export_path,
        }
    
    def save_to_file(self, file_path: str) -> None:
        """保存配置到文件"""
        try:
            with open(file_path, 'w', encoding='utf-8') as f:
                yaml.dump(self.to_dict(), f, default_flow_style=False, 
                         allow_unicode=True, indent=2)
        except Exception as e:
            raise ConfigurationError(f"保存配置文件失败: {str(e)}", 
                                   config_key=file_path, details={"error": str(e)})
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Config":
        """从字典创建配置"""
        config = cls()
        
        if "system" in data:
            config.system = SystemConfig(**data["system"])
        if "gps" in data:
            config.gps = GPSConfig(**data["gps"])
        if "encoder" in data:
            config.encoder = EncoderConfig(**data["encoder"])
        if "fusion" in data:
            config.fusion = FusionConfig(**data["fusion"])
        if "seeding" in data:
            config.seeding = SeedingConfig(**data["seeding"])
        if "seeder" in data:
            config.seeder = SeederConfig(**data["seeder"])
        if "communication" in data:
            config.communication = CommunicationConfig(**data["communication"])
        if "logging" in data:
            config.logging = LoggingConfig(**data["logging"])
        if "ui" in data:
            config.ui = UIConfig(**data["ui"])
        
        # 文件路径
        config.config_path = data.get("config_path", CONFIG_PATH)
        config.data_path = data.get("data_path", DATA_PATH)
        config.plans_path = data.get("plans_path", PLANS_PATH)
        config.logs_path = data.get("logs_path", LOGS_PATH)
        config.export_path = data.get("export_path", EXPORT_PATH)
        
        config._create_directories()
        return config
    
    @classmethod
    def from_file(cls, file_path: str) -> "Config":
        """从文件加载配置"""
        try:
            if not os.path.exists(file_path):
                # 如果配置文件不存在，创建默认配置
                config = cls()
                config.save_to_file(file_path)
                return config
            
            with open(file_path, 'r', encoding='utf-8') as f:
                data = yaml.safe_load(f)
            
            return cls.from_dict(data)
        
        except Exception as e:
            raise ConfigurationError(f"加载配置文件失败: {str(e)}", 
                                   config_key=file_path, details={"error": str(e)})
    
    def validate(self) -> bool:
        """验证配置的有效性"""
        try:
            # 验证GPS配置
            if not (4800 <= self.gps.baudrate <= 921600):
                raise ConfigurationError("GPS波特率超出有效范围", "gps.baudrate")
            
            if not (0.1 <= self.gps.timeout <= 30.0):
                raise ConfigurationError("GPS超时时间超出有效范围", "gps.timeout")
            
            # 验证编码器配置
            if self.encoder.pulses_per_revolution <= 0:
                raise ConfigurationError("编码器脉冲数必须大于0", "encoder.pulses_per_revolution")
            
            if not (0.1 <= self.encoder.wheel_diameter <= 2.0):
                raise ConfigurationError("编码器轮径超出有效范围", "encoder.wheel_diameter")
            
            # 验证融合配置
            if not (0.001 <= self.fusion.process_noise <= 1.0):
                raise ConfigurationError("融合过程噪声超出有效范围", "fusion.process_noise")
            
            if not (0.001 <= self.fusion.measurement_noise <= 1.0):
                raise ConfigurationError("融合测量噪声超出有效范围", "fusion.measurement_noise")
            
            # 验证播种配置
            if not (self.seeding.min_plot_length <= self.seeding.default_plot_length <= self.seeding.max_plot_length):
                raise ConfigurationError("默认小区长度超出有效范围", "seeding.default_plot_length")
            
            if not (self.seeding.min_seed_density <= self.seeding.default_seed_density <= self.seeding.max_seed_density):
                raise ConfigurationError("默认播种密度超出有效范围", "seeding.default_seed_density")
            
            # 验证通信配置
            if not (1 <= self.communication.modbus_port <= 65535):
                raise ConfigurationError("Modbus端口超出有效范围", "communication.modbus_port")
            
            if not (0.1 <= self.communication.modbus_timeout <= 30.0):
                raise ConfigurationError("Modbus超时时间超出有效范围", "communication.modbus_timeout")
            
            # 验证路径
            if not os.path.isdir(self.config_path):
                raise ConfigurationError("配置路径不存在", "config_path")
            
            if not os.path.isdir(self.data_path):
                raise ConfigurationError("数据路径不存在", "data_path")
            
            return True
        
        except ConfigurationError:
            raise
        except Exception as e:
            raise ConfigurationError(f"配置验证失败: {str(e)}", details={"error": str(e)})
    
    def get(self, key: str, default: Any = None) -> Any:
        """获取配置值，支持点号路径"""
        keys = key.split('.')
        value = self
        
        try:
            for k in keys:
                value = getattr(value, k)
            return value
        except AttributeError:
            return default
    
    def set(self, key: str, value: Any) -> None:
        """设置配置值，支持点号路径"""
        keys = key.split('.')
        obj = self
        
        # 导航到父对象
        for k in keys[:-1]:
            obj = getattr(obj, k)
        
        # 设置值
        setattr(obj, keys[-1], value)
    
    def merge(self, other: "Config") -> "Config":
        """合并另一个配置对象"""
        result = self.from_dict(self.to_dict())
        other_dict = other.to_dict()
        
        for section, values in other_dict.items():
            if isinstance(values, dict):
                section_obj = getattr(result, section)
                for key, value in values.items():
                    setattr(section_obj, key, value)
        
        return result


# 全局配置实例
_config_instance: Optional[Config] = None


def get_config() -> Config:
    """获取全局配置实例"""
    global _config_instance
    if _config_instance is None:
        raise ConfigurationError("配置未初始化，请先调用 init_config()")
    return _config_instance


def init_config(config_file: Optional[str] = None, create_default: bool = True) -> Config:
    """初始化配置"""
    global _config_instance
    
    if config_file is None:
        config_file = DEFAULT_CONFIG_FILE
    
    try:
        if os.path.exists(config_file):
            _config_instance = Config.from_file(config_file)
        else:
            _config_instance = Config()
            if create_default:
                _config_instance.save_to_file(config_file)
        
        _config_instance.validate()
        return _config_instance
    
    except Exception as e:
        raise handle_exception(e, "配置初始化")


def reload_config(config_file: Optional[str] = None) -> Config:
    """重新加载配置"""
    global _config_instance
    
    if config_file is None:
        config_file = DEFAULT_CONFIG_FILE
    
    _config_instance = Config.from_file(config_file)
    _config_instance.validate()
    return _config_instance


def save_config(config: Config, config_file: Optional[str] = None) -> None:
    """保存配置"""
    if config_file is None:
        config_file = DEFAULT_CONFIG_FILE
    
    config.validate()
    config.save_to_file(config_file)
