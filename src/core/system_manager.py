"""
系统管理器
负责整个系统的生命周期管理和各组件协调
"""
import logging
import threading
import time
from typing import Dict, Any, Optional
from dataclasses import dataclass
from enum import Enum

from .config import get_config
from .constants import *
from .exceptions import handle_exception


class SystemState(Enum):
    """系统状态枚举"""
    INIT = "init"
    READY = "ready"
    RUNNING = "running"
    SEEDING = "seeding"
    PAUSED = "paused"
    ERROR = "error"
    STOPPED = "stopped"


@dataclass
class SystemStatus:
    """系统状态数据类"""
    state: SystemState
    gps_connected: bool
    encoder_connected: bool
    fusion_active: bool
    current_position: Optional[Dict[str, float]]
    seeding_active: bool
    error_message: Optional[str]
    uptime: float


class SystemManager:
    """系统管理器"""
    
    def __init__(self, config):
        """初始化系统管理器"""
        self.config = config
        self.logger = logging.getLogger('SystemManager')
        self.state = SystemState.INIT
        self.start_time = None
        
        # 组件引用
        self.sensor_manager = None
        self.fusion_engine = None
        self.control_system = None
        self.communication_manager = None
        
        # 状态信息
        self.status = SystemStatus(
            state=SystemState.INIT,
            gps_connected=False,
            encoder_connected=False,
            fusion_active=False,
            current_position=None,
            seeding_active=False,
            error_message=None,
            uptime=0.0
        )
        
        # 控制标志
        self._running = False
        self._seeding = False
        
        self.logger.info("系统管理器初始化完成")
    
    def start(self):
        """启动系统"""
        try:
            if self._running:
                self.logger.warning("系统已在运行中")
                return
            
            self.logger.info("启动系统管理器...")
            self.start_time = time.time()
            self._running = True
            self.state = SystemState.READY
            
            # 启动各个组件
            self._initialize_components()
            
            # 启动主循环
            self._start_main_loop()
            
            self.logger.info("系统管理器启动完成")
            
        except Exception as e:
            self.logger.error(f"启动系统失败: {e}")
            self.state = SystemState.ERROR
            raise handle_exception(e, "系统启动")
    
    def _initialize_components(self):
        """初始化各个组件"""
        try:
            # 初始化传感器管理器
            from src.sensors.sensor_manager import SensorManager, SensorManagerConfig
            sensor_config = SensorManagerConfig(
                enable_gnss=True,
                enable_encoder=True,
                gnss_config=self.config.gps,
                encoder_config=self.config.encoder
            )
            self.sensor_manager = SensorManager(sensor_config)
            self.logger.info("传感器管理器初始化完成")
            
            # 初始化融合引擎
            from src.fusion.fusion_engine import FusionEngine, FusionConfig
            fusion_config = FusionConfig(
                algorithm=self.config.fusion.method,
                dt=0.02,
                gnss_enabled=True,
                encoder_enabled=True
            )
            self.fusion_engine = FusionEngine(fusion_config)
            self.logger.info("融合引擎初始化完成")
            
            # 初始化控制系统
            from src.control.pulse_generator import PulseGenerator
            self.control_system = PulseGenerator(self.config)
            self.logger.info("控制系统初始化完成")
            
            # 初始化通信管理器
            from src.communication.modbus_client import ModbusClient
            self.communication_manager = ModbusClient(self.config)
            self.logger.info("通信管理器初始化完成")
            
        except Exception as e:
            self.logger.error(f"组件初始化失败: {e}")
            raise
    
    def _start_main_loop(self):
        """启动主循环线程"""
        def main_loop():
            self.logger.info("启动主循环")
            
            while self._running:
                try:
                    # 更新系统状态
                    self._update_status()
                    
                    # 执行主要逻辑
                    if self.state == SystemState.READY:
                        self._handle_ready_state()
                    elif self.state == SystemState.SEEDING:
                        self._handle_seeding_state()
                    elif self.state == SystemState.PAUSED:
                        self._handle_paused_state()
                    
                    time.sleep(0.1)  # 10Hz更新频率
                    
                except Exception as e:
                    self.logger.error(f"主循环错误: {e}")
                    self.state = SystemState.ERROR
                    self.status.error_message = str(e)
                    time.sleep(1.0)
            
            self.logger.info("主循环结束")
        
        # 启动主循环线程
        main_thread = threading.Thread(target=main_loop, daemon=True)
        main_thread.start()
    
    def _update_status(self):
        """更新系统状态"""
        current_time = time.time()
        if self.start_time:
            self.status.uptime = current_time - self.start_time
        
        # 更新传感器连接状态
        if self.sensor_manager:
            sensor_status = self.sensor_manager.get_status()
            self.status.gps_connected = sensor_status.get('gnss_connected', False)
            self.status.encoder_connected = sensor_status.get('encoder_connected', False)
        
        # 更新融合引擎状态
        if self.fusion_engine:
            try:
                if hasattr(self.fusion_engine, 'is_active'):
                    self.status.fusion_active = self.fusion_engine.is_active()
                # 获取当前位置（如果存在这个方法）
                if hasattr(self.fusion_engine, 'get_current_position'):
                    self.status.current_position = self.fusion_engine.get_current_position()
            except Exception as e:
                self.logger.warning(f"获取融合引擎状态失败: {e}")
        
        # 更新播种状态
        self.status.seeding_active = self._seeding
        
        self.status.state = self.state
    
    def _handle_ready_state(self):
        """处理就绪状态"""
        # 在就绪状态下，系统等待播种命令
        pass
    
    def _handle_seeding_state(self):
        """处理播种状态"""
        try:
            # 执行播种逻辑
            if self.fusion_engine and self.control_system:
                try:
                    # 获取当前位置（如果存在这个方法）
                    if hasattr(self.fusion_engine, 'get_current_position') and hasattr(self.control_system, 'update_position'):
                        position = self.fusion_engine.get_current_position()
                        if position:
                            self.control_system.update_position(position)
                except Exception as e:
                    self.logger.warning(f"播种控制错误: {e}")
            
        except Exception as e:
            self.logger.error(f"播种状态处理错误: {e}")
            self.pause_seeding()
    
    def _handle_paused_state(self):
        """处理暂停状态"""
        # 暂停状态下不执行播种逻辑
        pass
    
    def stop(self):
        """停止系统"""
        if not self._running:
            return
        
        self.logger.info("停止系统管理器...")
        self._running = False
        self.state = SystemState.STOPPED
        
        try:
            # 停止各个组件
            if self.sensor_manager:
                self.sensor_manager.stop()
            
            if self.fusion_engine:
                self.fusion_engine.stop()
            
            if self.control_system:
                self.control_system.stop()
            
            if self.communication_manager:
                self.communication_manager.disconnect()
            
            self.logger.info("系统管理器已停止")
            
        except Exception as e:
            self.logger.error(f"停止系统时出错: {e}")
    
    def start_seeding(self) -> bool:
        """开始播种"""
        try:
            if self.state not in [SystemState.READY, SystemState.PAUSED]:
                self.logger.warning(f"当前状态 {self.state} 不能开始播种")
                return False
            
            self.logger.info("开始播种...")
            self._seeding = True
            self.state = SystemState.SEEDING
            
            # 启动必要的组件
            if self.sensor_manager:
                self.sensor_manager.start()
            
            if self.fusion_engine:
                self.fusion_engine.start()
            
            if self.control_system:
                self.control_system.start()
            
            self.logger.info("播种已启动")
            return True
            
        except Exception as e:
            self.logger.error(f"开始播种失败: {e}")
            self.state = SystemState.ERROR
            return False
    
    def stop_seeding(self) -> bool:
        """停止播种"""
        try:
            if not self._seeding:
                self.logger.warning("播种未在运行")
                return True
            
            self.logger.info("停止播种...")
            self._seeding = False
            self.state = SystemState.READY
            
            # 停止播种相关组件
            if self.control_system:
                try:
                    if hasattr(self.control_system, 'stop_seeding'):
                        self.control_system.stop_seeding()
                except Exception as e:
                    self.logger.warning(f"停止播种控制失败: {e}")
            
            self.logger.info("播种已停止")
            return True
            
        except Exception as e:
            self.logger.error(f"停止播种失败: {e}")
            return False
    
    def pause_seeding(self):
        """暂停播种"""
        try:
            if self.state == SystemState.SEEDING:
                self.logger.info("暂停播种")
                self._seeding = False
                self.state = SystemState.PAUSED
                
                if self.control_system:
                    try:
                        if hasattr(self.control_system, 'pause'):
                            self.control_system.pause()
                    except Exception as e:
                        self.logger.warning(f"暂停控制失败: {e}")
            
        except Exception as e:
            self.logger.error(f"暂停播种失败: {e}")
    
    def resume_seeding(self):
        """恢复播种"""
        try:
            if self.state == SystemState.PAUSED:
                self.logger.info("恢复播种")
                self._seeding = True
                self.state = SystemState.SEEDING
                
                if self.control_system:
                    try:
                        if hasattr(self.control_system, 'resume'):
                            self.control_system.resume()
                    except Exception as e:
                        self.logger.warning(f"恢复控制失败: {e}")
            
        except Exception as e:
            self.logger.error(f"恢复播种失败: {e}")
    
    def get_system_status(self) -> Dict[str, Any]:
        """获取系统状态"""
        return {
            "系统状态": self.state.value,
            "GPS连接": "已连接" if self.status.gps_connected else "未连接",
            "编码器连接": "已连接" if self.status.encoder_connected else "未连接",
            "融合引擎": "活跃" if self.status.fusion_active else "非活跃",
            "播种状态": "运行中" if self.status.seeding_active else "停止",
            "当前坐标": f"{self.status.current_position}" if self.status.current_position else "未知",
            "运行时间": f"{self.status.uptime:.1f}秒",
            "错误信息": self.status.error_message or "无"
        }
    
    def get_detailed_status(self) -> Dict[str, Any]:
        """获取详细系统状态"""
        detailed_status = self.get_system_status()
        
        # 添加组件状态
        if self.sensor_manager:
            detailed_status["传感器状态"] = self.sensor_manager.get_status()
        
        if self.fusion_engine:
            try:
                if hasattr(self.fusion_engine, 'get_status'):
                    detailed_status["融合状态"] = self.fusion_engine.get_status()
                elif hasattr(self.fusion_engine, 'is_active'):
                    detailed_status["融合状态"] = "运行中" if self.fusion_engine.is_active() else "未运行"
                else:
                    detailed_status["融合状态"] = "未实现状态检查"
            except Exception as e:
                detailed_status["融合状态"] = f"获取状态失败: {e}"
        
        if self.control_system:
            try:
                if hasattr(self.control_system, 'get_status'):
                    detailed_status["控制状态"] = self.control_system.get_status()
                else:
                    detailed_status["控制状态"] = "未实现状态检查"
            except Exception as e:
                detailed_status["控制状态"] = f"获取状态失败: {e}"
        
        if self.communication_manager:
            try:
                if hasattr(self.communication_manager, 'get_status'):
                    detailed_status["通信状态"] = self.communication_manager.get_status()
                else:
                    detailed_status["通信状态"] = "未实现状态检查"
            except Exception as e:
                detailed_status["通信状态"] = f"获取状态失败: {e}"
        
        return detailed_status
    
    def is_running(self) -> bool:
        """检查系统是否在运行"""
        return self._running
    
    def is_seeding(self) -> bool:
        """检查是否在播种"""
        return self._seeding
    
    def get_state(self) -> SystemState:
        """获取当前系统状态"""
        return self.state
    
    def set_error(self, error_message: str):
        """设置错误状态"""
        self.logger.error(f"设置系统错误: {error_message}")
        self.state = SystemState.ERROR
        self.status.error_message = error_message
        
        # 停止播种
        if self._seeding:
            self.stop_seeding()
    
    def clear_error(self):
        """清除错误状态"""
        if self.state == SystemState.ERROR:
            self.logger.info("清除错误状态")
            self.state = SystemState.READY
            self.status.error_message = None