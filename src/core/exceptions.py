"""
自定义异常模块
"""
from typing import Optional, Dict, Any


class GPSSeederException(Exception):
    """智能育种系统基础异常类"""
    def __init__(self, message: str, error_code: Optional[str] = None, details: Optional[Dict[str, Any]] = None):
        super().__init__(message)
        self.message = message
        self.error_code = error_code
        self.details = details or {}
    
    def __str__(self):
        if self.error_code:
            return f"[{self.error_code}] {self.message}"
        return self.message


class ConfigurationError(GPSSeederException):
    """配置错误异常"""
    def __init__(self, message: str, config_key: Optional[str] = None, details: Optional[Dict[str, Any]] = None):
        super().__init__(message, "CONFIG_ERROR", details)
        self.config_key = config_key


class SensorError(GPSSeederException):
    """传感器错误异常"""
    def __init__(self, message: str, sensor_type: Optional[str] = None, details: Optional[Dict[str, Any]] = None):
        super().__init__(message, "SENSOR_ERROR", details)
        self.sensor_type = sensor_type


class GNSSError(SensorError):
    """GNSS传感器错误异常"""
    def __init__(self, message: str, gnss_type: str = "unknown", details: Optional[Dict[str, Any]] = None):
        super().__init__(message, "GNSS_ERROR", details)
        self.gnss_type = gnss_type


class EncoderError(SensorError):
    """编码器错误异常"""
    def __init__(self, message: str, encoder_id: Optional[str] = None, details: Optional[Dict[str, Any]] = None):
        super().__init__(message, "ENCODER_ERROR", details)
        self.encoder_id = encoder_id


class FusionError(GPSSeederException):
    """传感器融合错误异常"""
    def __init__(self, message: str, fusion_method: Optional[str] = None, details: Optional[Dict[str, Any]] = None):
        super().__init__(message, "FUSION_ERROR", details)
        self.fusion_method = fusion_method


class PlanningError(GPSSeederException):
    """播种规划错误异常"""
    def __init__(self, message: str, plan_id: Optional[str] = None, details: Optional[Dict[str, Any]] = None):
        super().__init__(message, "PLANNING_ERROR", details)
        self.plan_id = plan_id


class ControlError(GPSSeederException):
    """控制指令错误异常"""
    def __init__(self, message: str, command_type: Optional[str] = None, details: Optional[Dict[str, Any]] = None):
        super().__init__(message, "CONTROL_ERROR", details)
        self.command_type = command_type


class CommunicationError(GPSSeederException):
    """通信错误异常"""
    def __init__(self, message: str, protocol: Optional[str] = None, target: Optional[str] = None, details: Optional[Dict[str, Any]] = None):
        super().__init__(message, "COMM_ERROR", details)
        self.protocol = protocol
        self.target = target


class ModbusError(CommunicationError):
    """Modbus通信错误异常"""
    def __init__(self, message: str, function_code: Optional[int] = None, exception_code: Optional[int] = None, details: Optional[Dict[str, Any]] = None):
        super().__init__(message, "MODBUS", target=None, details=details)
        self.function_code = function_code
        self.exception_code = exception_code


class DatabaseError(GPSSeederException):
    """数据库错误异常"""
    def __init__(self, message: str, operation: Optional[str] = None, table: Optional[str] = None, details: Optional[Dict[str, Any]] = None):
        super().__init__(message, "DB_ERROR", details)
        self.operation = operation
        self.table = table


class ValidationError(GPSSeederException):
    """数据验证错误异常"""
    def __init__(self, message: str, field: Optional[str] = None, value: Any = None, details: Optional[Dict[str, Any]] = None):
        super().__init__(message, "VALIDATION_ERROR", details)
        self.field = field
        self.value = value


class GPSDataError(GPSSeederException):
    """GPS数据错误异常"""
    def __init__(self, message: str, data_quality: Optional[str] = None, coordinates: Optional[tuple] = None, details: Optional[Dict[str, Any]] = None):
        super().__init__(message, "GPS_DATA_ERROR", details)
        self.data_quality = data_quality
        self.coordinates = coordinates


class CalibrationError(GPSSeederException):
    """校准错误异常"""
    def __init__(self, message: str, calibration_type: Optional[str] = None, details: Optional[Dict[str, Any]] = None):
        super().__init__(message, "CALIBRATION_ERROR", details)
        self.calibration_type = calibration_type


class HardwareError(GPSSeederException):
    """硬件错误异常"""
    def __init__(self, message: str, device: Optional[str] = None, status: Optional[str] = None, details: Optional[Dict[str, Any]] = None):
        super().__init__(message, "HARDWARE_ERROR", details)
        self.device = device
        self.status = status


class TimeoutError(GPSSeederException):
    """超时错误异常"""
    def __init__(self, message: str, timeout_duration: Optional[float] = None, operation: Optional[str] = None, details: Optional[Dict[str, Any]] = None):
        super().__init__(message, "TIMEOUT_ERROR", details)
        self.timeout_duration = timeout_duration
        self.operation = operation


class SafetyError(GPSSeederException):
    """安全错误异常"""
    def __init__(self, message: str, safety_level: Optional[str] = None, trigger: Optional[str] = None, details: Optional[Dict[str, Any]] = None):
        super().__init__(message, "SAFETY_ERROR", details)
        self.safety_level = safety_level
        self.trigger = trigger


class FileError(GPSSeederException):
    """文件操作错误异常"""
    def __init__(self, message: str, file_path: Optional[str] = None, operation: Optional[str] = None, details: Optional[Dict[str, Any]] = None):
        super().__init__(message, "FILE_ERROR", details)
        self.file_path = file_path
        self.operation = operation


class NetworkError(CommunicationError):
    """网络通信错误异常"""
    def __init__(self, message: str, host: Optional[str] = None, port: Optional[int] = None, details: Optional[Dict[str, Any]] = None):
        super().__init__(message, "NETWORK", target=None, details=details)
        self.host = host
        self.port = port


class PermissionError(GPSSeederException):
    """权限错误异常"""
    def __init__(self, message: str, resource: Optional[str] = None, action: Optional[str] = None, details: Optional[Dict[str, Any]] = None):
        super().__init__(message, "PERMISSION_ERROR", details)
        self.resource = resource
        self.action = action


class StateError(GPSSeederException):
    """状态错误异常"""
    def __init__(self, message: str, current_state: Optional[str] = None, expected_state: Optional[str] = None, details: Optional[Dict[str, Any]] = None):
        super().__init__(message, "STATE_ERROR", details)
        self.current_state = current_state
        self.expected_state = expected_state


def handle_exception(exception: Exception, context: str = "") -> GPSSeederException:
    """
    将标准异常转换为系统自定义异常
    
    Args:
        exception: 原始异常
        context: 异常上下文信息
        
    Returns:
        GPSSeederException: 转换后的异常
    """
    if isinstance(exception, GPSSeederException):
        return exception
    
    # 处理常见的Python异常类型
    if isinstance(exception, FileNotFoundError):
        return FileError(f"文件未找到: {str(exception)}", operation=context)
    elif isinstance(exception, PermissionError):
        return PermissionError(f"权限不足: {str(exception)}", resource=context)
    elif isinstance(exception, TimeoutError):
        return TimeoutError(f"操作超时: {str(exception)}", operation=context)
    elif isinstance(exception, ConnectionError):
        return CommunicationError(f"连接错误: {str(exception)}", target=context)
    elif isinstance(exception, ValueError):
        return ValidationError(f"数值错误: {str(exception)}", details={"context": context})
    elif isinstance(exception, TypeError):
        return ValidationError(f"类型错误: {str(exception)}", details={"context": context})
    elif isinstance(exception, ImportError):
        return GPSSeederException(f"导入错误: {str(exception)}", "IMPORT_ERROR", {"context": context})
    else:
        # 通用异常处理
        return GPSSeederException(f"未知错误: {str(exception)}", "UNKNOWN_ERROR", {
            "context": context,
            "exception_type": type(exception).__name__
        })
