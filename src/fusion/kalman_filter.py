"""
卡尔曼滤波器模块 - 使用NumPy优化
"""
from typing import Optional, Tuple, Dict, Any
from dataclasses import dataclass
import math
import time
import numpy as np


@dataclass
class KalmanFilterConfig:
    """卡尔曼滤波器配置"""
    process_noise: float = 0.1
    measurement_noise: float = 1.0
    initial_uncertainty: float = 1.0
    dt: float = 0.02  # 20ms更新周期
    
    # 状态维度: [x, y, vx, vy]
    state_dim: int = 4
    measurement_dim: int = 2  # [x, y]


class KalmanFilter:
    """标准卡尔曼滤波器 - NumPy实现"""
    
    def __init__(self, config: KalmanFilterConfig):
        """
        初始化卡尔曼滤波器
        
        Args:
            config: 滤波器配置
        """
        self.config = config
        
        # 状态向量: [x, y, vx, vy]
        self.state = np.zeros(config.state_dim)
        
        # 状态协方差矩阵 (4x4)
        self.state_covariance = np.eye(config.state_dim) * config.initial_uncertainty
        
        # 初始化系统矩阵
        self._initialize_matrices()
        
        # 统计信息
        self.stats = {
            "prediction_count": 0,
            "update_count": 0,
            "last_update_time": None,
            "average_uncertainty": 0.0,
        }
    
    def _initialize_matrices(self) -> None:
        """初始化系统矩阵"""
        dt = self.config.dt
        
        # 状态转移矩阵 F (4x4)
        # [1, 0, dt, 0 ]
        # [0, 1, 0, dt ]
        # [0, 0, 1,  0 ]
        # [0, 0, 0,  1 ]
        self.F = np.array([
            [1, 0, dt, 0],
            [0, 1, 0, dt],
            [0, 0, 1,  0],
            [0, 0, 0,  1]
        ])
        
        # 观测矩阵 H (2x4) - 只观测位置
        # [1, 0, 0, 0]
        # [0, 1, 0, 0]
        self.H = np.array([
            [1, 0, 0, 0],
            [0, 1, 0, 0]
        ])
        
        # 过程噪声协方差矩阵 Q (4x4)
        self.Q = np.eye(4) * self.config.process_noise
        
        # 观测噪声协方差矩阵 R (2x2)
        self.R = np.eye(2) * self.config.measurement_noise
    
    def predict(self, dt: Optional[float] = None) -> None:
        """
        预测步骤
        
        Args:
            dt: 时间间隔(秒)，如果为None则使用配置值
        """
        try:
            if dt is not None:
                self._update_transition_matrix(dt)
            else:
                # 如果dt改变了，确保F矩阵也更新
                if abs(self.F[0, 2] - self.config.dt) > 1e-9:
                    self._update_transition_matrix(self.config.dt)
            
            # 状态预测: x_pred = F * x
            self.state = self.F @ self.state
            
            # 协方差预测: P_pred = F * P * F^T + Q
            self.state_covariance = self.F @ self.state_covariance @ self.F.T + self.Q
            
            self.stats["prediction_count"] += 1
            
        except Exception as e:
            raise Exception(f"卡尔曼滤波预测失败: {e}")
    
    def _update_transition_matrix(self, dt: float) -> None:
        """
        更新状态转移矩阵
        
        Args:
            dt: 时间间隔(秒)
        """
        self.F = np.array([
            [1, 0, dt, 0],
            [0, 1, 0, dt],
            [0, 0, 1,  0],
            [0, 0, 0,  1]
        ])
    
    def update(self, measurement: list, measurement_noise: Optional[list] = None) -> None:
        """
        更新步骤
        
        Args:
            measurement: 观测向量 [x, y]
            measurement_noise: 观测噪声协方差，如果为None则使用配置值
        """
        try:
            z = np.array(measurement)
            
            # 使用自定义观测噪声
            if measurement_noise is not None:
                R = np.array(measurement_noise)
            else:
                R = self.R
            
            # 创新(残差): y = z - H * x_pred
            y = z - self.H @ self.state
            
            # 创新协方差: S = H * P_pred * H^T + R
            S = self.H @ self.state_covariance @ self.H.T + R
            
            # 卡尔曼增益: K = P_pred * H^T * S^-1
            try:
                S_inv = np.linalg.inv(S)
            except np.linalg.LinAlgError:
                # 如果矩阵奇异，使用伪逆
                S_inv = np.linalg.pinv(S)
                
            K = self.state_covariance @ self.H.T @ S_inv
            
            # 状态更新: x = x_pred + K * y
            self.state = self.state + K @ y
            
            # 协方差更新: P = (I - K * H) * P_pred
            I = np.eye(self.config.state_dim)
            self.state_covariance = (I - K @ self.H) @ self.state_covariance
            
            # 更新统计信息
            self.stats["update_count"] += 1
            self.stats["last_update_time"] = time.time()
            self.stats["average_uncertainty"] = np.trace(self.state_covariance) / self.config.state_dim
            
        except Exception as e:
            raise Exception(f"卡尔曼滤波更新失败: {e}")
    
    def get_state(self) -> list:
        """
        获取当前状态
        
        Returns:
            状态向量 [x, y, vx, vy]
        """
        return self.state.tolist()
    
    def get_covariance(self) -> list:
        """
        获取当前协方差矩阵
        
        Returns:
            协方差矩阵
        """
        return self.state_covariance.tolist()
    
    def get_uncertainty(self) -> float:
        """
        获取位置不确定性
        
        Returns:
            位置不确定性(米)
        """
        return math.sqrt(self.state_covariance[0, 0] + self.state_covariance[1, 1])
    
    def get_velocity_uncertainty(self) -> float:
        """
        获取速度不确定性
        
        Returns:
            速度不确定性(m/s)
        """
        return math.sqrt(self.state_covariance[2, 2] + self.state_covariance[3, 3])
    
    def reset(self, initial_state: Optional[list] = None, 
             initial_covariance: Optional[list] = None) -> None:
        """
        重置滤波器
        
        Args:
            initial_state: 初始状态向量
            initial_covariance: 初始协方差矩阵
        """
        if initial_state is not None:
            self.state = np.array(initial_state)
        else:
            self.state = np.zeros(self.config.state_dim)
        
        if initial_covariance is not None:
            self.state_covariance = np.array(initial_covariance)
        else:
            self.state_covariance = np.eye(self.config.state_dim) * self.config.initial_uncertainty
        
        # 重新初始化系统矩阵（重要：确保Q矩阵存在）
        self._initialize_matrices()
        
        # 重置统计信息
        self.stats = {
            "prediction_count": 0,
            "update_count": 0,
            "last_update_time": None,
            "average_uncertainty": 0.0,
        }
    
    def process_gps_measurement(self, gps_data, dt: float):
        """
        处理GPS测量数据
        
        Args:
            gps_data: GPS数据对象
            dt: 时间间隔(秒)
            
        Returns:
            融合状态字典
        """
        try:
            # 预测步骤
            self.predict(dt)
            
            # 更新步骤
            if hasattr(gps_data, 'is_valid') and gps_data.is_valid:
                measurement = [gps_data.latitude, gps_data.longitude]
                
                # 根据GPS质量调整观测噪声
                measurement_noise = np.eye(2)
                if hasattr(gps_data, 'quality'):
                    if gps_data.quality == 4:  # RTK固定解
                        np.fill_diagonal(measurement_noise, 0.01)
                    elif gps_data.quality == 5:  # RTK浮点解
                        np.fill_diagonal(measurement_noise, 0.1)
                    else:
                        np.fill_diagonal(measurement_noise, 1.0)
                else:
                    np.fill_diagonal(measurement_noise, 1.0)
                
                self.update(measurement, measurement_noise.tolist())
            
            return self._to_fused_state(gps_data, True, False, True)
            
        except Exception as e:
            raise Exception(f"GPS测量处理失败: {e}")
    
    def process_encoder_measurement(self, encoder_data, dt: float):
        """
        处理编码器测量数据
        
        Args:
            encoder_data: 编码器数据对象
            dt: 时间间隔(秒)
            
        Returns:
            融合状态字典
        """
        try:
            # 预测步骤
            self.predict(dt)
            
            # 编码器提供速度信息，更新状态的速度分量
            if hasattr(encoder_data, 'is_moving') and encoder_data.is_moving():
                speed = getattr(encoder_data, 'speed', 0.0)
                
                # 假设前进方向为北向(可以根据需要调整)
                vx = 0.0  # 东向速度
                vy = speed  # 北向速度
                
                # 观测矩阵 (只观测速度分量)
                # 备份原观测矩阵
                original_H = self.H
                
                self.H = np.array([
                    [0, 0, 1, 0],  # 观测vx
                    [0, 0, 0, 1]   # 观测vy
                ])
                
                measurement = [vx, vy]
                measurement_noise = np.eye(2) * 0.1  # 编码器速度观测噪声
                
                self.update(measurement, measurement_noise.tolist())
                self.H = original_H  # 恢复原观测矩阵
            
            return self._to_fused_state(encoder_data, False, True, False)
            
        except Exception as e:
            raise Exception(f"编码器测量处理失败: {e}")
    
    def _to_fused_state(self, data, gnss_available: bool, encoder_available: bool, 
                      position_available: bool = True):
        """
        转换为融合状态字典
        
        Args:
            data: 原始数据对象
            gnss_available: GNSS是否可用
            encoder_available: 编码器是否可用
            position_available: 位置信息是否可用
            
        Returns:
            融合状态字典
        """
        timestamp = getattr(data, 'timestamp', time.time())
        # 安全的时间戳处理
        try:
            # 检查是否已经是数字类型
            if isinstance(timestamp, (int, float)):
                timestamp = float(timestamp)
            elif hasattr(timestamp, 'timestamp'):  # 如果是datetime对象
                timestamp = timestamp.timestamp()
            else:
                timestamp = time.time()
        except (AttributeError, TypeError, ValueError):
            timestamp = time.time()
        
        # 计算置信度
        uncertainty = self.get_uncertainty()
        if uncertainty < 0.1:
            confidence = 1.0
        elif uncertainty < 1.0:
            confidence = 1.0 - uncertainty * 0.5
        else:
            confidence = 0.1
        
        # 检查是否有位置信息
        if position_available:
            position = (float(self.state[0]), float(self.state[1]))
        else:
            position = (0.0, 0.0)
        
        velocity = (float(self.state[2]), float(self.state[3]))
        heading = math.atan2(velocity[1], velocity[0]) * 180.0 / math.pi if velocity[0] != 0 or velocity[1] != 0 else 0.0
        
        return {
            "timestamp": timestamp,
            "position": position,
            "velocity": velocity,
            "heading": heading,
            "confidence": confidence,
            "gnss_available": gnss_available,
            "encoder_available": encoder_available,
        }
