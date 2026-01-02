"""
控制指令模型
"""
from datetime import datetime
from enum import Enum
from typing import Optional


class CommandType(Enum):
    """指令类型枚举"""
    SWITCH = "switch"           # 开关指令
    MOTOR = "motor"             # 电机指令
    PULSE = "pulse"             # 脉冲指令
    EMERGENCY_STOP = "emergency_stop"  # 紧急停止
    SEEDING_START = "seeding_start"    # 开始播种
    SEEDING_STOP = "seeding_stop"      # 停止播种


class SwitchAction(Enum):
    """开关动作枚举"""
    OPEN = True                 # 打开
    CLOSE = False               # 关闭


class MotorMode(Enum):
    """电机模式枚举"""
    POSITION = "position"       # 位置模式
    VELOCITY = "velocity"       # 速度模式
    TORQUE = "torque"           # 力矩模式


class ControlCommand:
    """控制指令基类"""
    def __init__(self, timestamp: datetime, command_type: CommandType, 
                 priority: int = 1, source: str = "system", 
                 target_id: Optional[str] = None, 
                 execute_time: Optional[datetime] = None, 
                 timeout: float = 10.0):
        self.timestamp = timestamp
        self.command_type = command_type
        self.priority = priority
        self.source = source
        self.target_id = target_id
        self.execute_time = execute_time
        self.timeout = timeout
    
    @property
    def is_expired(self) -> bool:
        """检查指令是否已过期"""
        if self.execute_time is None:
            return False
        return datetime.now() > self.execute_time
    
    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "timestamp": self.timestamp.isoformat(),
            "command_type": self.command_type.value,
            "priority": self.priority,
            "source": self.source,
            "target_id": self.target_id,
            "execute_time": self.execute_time.isoformat() if self.execute_time else None,
            "timeout": self.timeout,
            "is_expired": self.is_expired,
        }


class SwitchCommand(ControlCommand):
    """开关控制指令"""
    def __init__(self, switch_id: int, action: SwitchAction, duration: float = 0.1,
                 timestamp: Optional[datetime] = None, command_type: Optional[CommandType] = None,
                 priority: int = 1, source: str = "system", target_id: Optional[str] = None, 
                 execute_time: Optional[datetime] = None, timeout: float = 10.0):
        if timestamp is None:
            timestamp = datetime.now()
        if command_type is None:
            command_type = CommandType.SWITCH
        
        super().__init__(timestamp, command_type, priority, source, target_id, execute_time, timeout)
        self.switch_id = switch_id
        self.action = action
        self.duration = duration
    
    @property
    def is_open(self) -> bool:
        """检查是否打开"""
        return self.action == SwitchAction.OPEN
    
    def to_dict(self) -> dict:
        """转换为字典"""
        base_dict = super().to_dict()
        base_dict.update({
            "switch_id": self.switch_id,
            "action": self.action.value,
            "duration": self.duration,
            "is_open": self.is_open,
        })
        return base_dict


class MotorCommand(ControlCommand):
    """电机控制指令"""
    def __init__(self, motor_id: int, mode: MotorMode, target_speed: float = 0.0, 
                 target_angle: float = 0.0, target_torque: float = 0.0, 
                 acceleration: float = 100.0, deceleration: float = 100.0,
                 timestamp: Optional[datetime] = None, command_type: Optional[CommandType] = None,
                 priority: int = 1, source: str = "system", target_id: Optional[str] = None, 
                 execute_time: Optional[datetime] = None, timeout: float = 10.0):
        if timestamp is None:
            timestamp = datetime.now()
        if command_type is None:
            command_type = CommandType.MOTOR
        
        super().__init__(timestamp, command_type, priority, source, target_id, execute_time, timeout)
        self.motor_id = motor_id
        self.mode = mode
        self.target_speed = target_speed
        self.target_angle = target_angle
        self.target_torque = target_torque
        self.acceleration = acceleration
        self.deceleration = deceleration
    
    @property
    def target_position(self) -> float:
        """获取目标位置(角度)"""
        return self.target_angle
    
    def to_dict(self) -> dict:
        """转换为字典"""
        base_dict = super().to_dict()
        base_dict.update({
            "motor_id": self.motor_id,
            "mode": self.mode.value,
            "target_speed": self.target_speed,
            "target_angle": self.target_angle,
            "target_torque": self.target_torque,
            "target_position": self.target_position,
            "acceleration": self.acceleration,
            "deceleration": self.deceleration,
        })
        return base_dict


class PulseCommand(ControlCommand):
    """脉冲控制指令"""
    def __init__(self, pulse_count: int, pulse_frequency: float = 1000.0, direction: int = 1,
                 timestamp: Optional[datetime] = None, command_type: Optional[CommandType] = None,
                 priority: int = 1, source: str = "system", target_id: Optional[str] = None, 
                 execute_time: Optional[datetime] = None, timeout: float = 10.0):
        if timestamp is None:
            timestamp = datetime.now()
        if command_type is None:
            command_type = CommandType.PULSE
        
        super().__init__(timestamp, command_type, priority, source, target_id, execute_time, timeout)
        self.pulse_count = pulse_count
        self.pulse_frequency = pulse_frequency
        self.direction = direction
    
    @property
    def duration(self) -> float:
        """计算脉冲持续时间(秒)"""
        if self.pulse_frequency <= 0:
            return 0.0
        return self.pulse_count / self.pulse_frequency
    
    @property
    def is_forward(self) -> bool:
        """检查是否正转"""
        return self.direction > 0
    
    def to_dict(self) -> dict:
        """转换为字典"""
        base_dict = super().to_dict()
        base_dict.update({
            "pulse_count": self.pulse_count,
            "pulse_frequency": self.pulse_frequency,
            "direction": self.direction,
            "duration": self.duration,
            "is_forward": self.is_forward,
        })
        return base_dict


class EmergencyStopCommand(ControlCommand):
    """紧急停止指令"""
    def __init__(self, reason: str = "manual", stop_all: bool = True,
                 timestamp: Optional[datetime] = None, command_type: Optional[CommandType] = None,
                 priority: int = 10, source: str = "system", target_id: Optional[str] = None, 
                 execute_time: Optional[datetime] = None, timeout: float = 1.0):
        if timestamp is None:
            timestamp = datetime.now()
        if command_type is None:
            command_type = CommandType.EMERGENCY_STOP
        
        super().__init__(timestamp, command_type, priority, source, target_id, execute_time, timeout)
        self.reason = reason
        self.stop_all = stop_all
    
    def to_dict(self) -> dict:
        """转换为字典"""
        base_dict = super().to_dict()
        base_dict.update({
            "reason": self.reason,
            "stop_all": self.stop_all,
        })
        return base_dict


class SeedingCommand(ControlCommand):
    """播种控制指令"""
    def __init__(self, command_type_enum: CommandType, plot_id: Optional[int] = None, 
                 seed_type: Optional[str] = None, timestamp: Optional[datetime] = None, 
                 command_type: Optional[CommandType] = None, priority: int = 1, 
                 source: str = "system", target_id: Optional[str] = None, 
                 execute_time: Optional[datetime] = None, timeout: float = 10.0):
        if timestamp is None:
            timestamp = datetime.now()
        if command_type is None:
            command_type = command_type_enum
        
        super().__init__(timestamp, command_type, priority, source, target_id, execute_time, timeout)
        self.command_type_enum = command_type_enum
        self.plot_id = plot_id
        self.seed_type = seed_type
    
    def to_dict(self) -> dict:
        """转换为字典"""
        base_dict = super().to_dict()
        base_dict.update({
            "plot_id": self.plot_id,
            "seed_type": self.seed_type,
        })
        return base_dict


# 便利函数
def create_switch_command(switch_id: int, action: SwitchAction, 
                         duration: float = 0.1, **kwargs) -> SwitchCommand:
    """创建开关指令"""
    return SwitchCommand(
        switch_id=switch_id,
        action=action,
        duration=duration,
        **kwargs
    )


def create_motor_command(motor_id: int, mode: MotorMode, 
                        target_speed: float = 0.0, target_angle: float = 0.0,
                        **kwargs) -> MotorCommand:
    """创建电机指令"""
    return MotorCommand(
        motor_id=motor_id,
        mode=mode,
        target_speed=target_speed,
        target_angle=target_angle,
        **kwargs
    )


def create_pulse_command(pulse_count: int, **kwargs) -> PulseCommand:
    """创建脉冲指令"""
    return PulseCommand(
        pulse_count=pulse_count,
        **kwargs
    )


def create_emergency_stop_command(reason: str = "manual", **kwargs) -> EmergencyStopCommand:
    """创建紧急停止指令"""
    return EmergencyStopCommand(
        reason=reason,
        **kwargs
    )