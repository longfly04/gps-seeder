"""
扩展卡尔曼滤波器模块 (EKF) - 使用NumPy优化
适用于非线性系统的状态估计
"""
from typing import Optional, Tuple, Dict, Any, Callable
from dataclasses import dataclass
import math
import time
import numpy as np


@dataclass
class EKFConfig:
    """扩展卡尔曼滤波器配置"""
    process_noise: float = 0.1
    measurement_noise: float = 1.0
    initial_uncertainty: float = 1.0
    dt: float = 0.02  # 20ms更新周期
    
    # 状态维度: [x, y, vx, vy]
    state_dim: int = 4
    measurement_dim: int = 2  # [x, y]


class ExtendedKalmanFilter:
    """扩展卡尔曼滤波器 - NumPy实现"""
    
    def __init__(self, config: EKFConfig):
        """
        初始化扩展卡尔曼滤波器
        
        Args:
            config: 滤波器配置
        """
        self.config = config
        
        # 状态向量: [x, y, vx, vy]
        self.state = np.zeros(config.state_dim)
        
        # 状态协方差矩阵 (4x4)
        self.state_covariance = np.eye(config.state_dim) * config.initial_uncertainty
        
        # 统计信息
        self.stats = {
            "prediction_count": 0,
            "update_count": 0,
            "last_update_time": None,
            "average_uncertainty": 0.0,
        }
    
    def _numerical_jacobian(self, func: Callable, x: np.ndarray, h: float = 1e-6) -> np.ndarray:
        """
        计算函数的数值雅可比矩阵
        
        Args:
            func: 函数 f(x)
            x: 输入向量
            h: 数值差分步长
            
        Returns:
            雅可比矩阵
        """
        n = len(x)
        f_x = np.array(func(x))
        m = len(f_x)
        J = np.zeros((m, n))
        
        for i in range(n):
            # 计算前向差分
            x_plus = x.copy()
            x_plus[i] += h
            
            f_x_plus = np.array(func(x_plus))
            
            # 计算偏导数
            J[:, i] = (f_x_plus - f_x) / h
        
        return J
    
    def _nonlinear_motion_model(self, x: np.ndarray, dt: float) -> np.ndarray:
        """
        非线性运动模型
        
        Args:
            x: 状态向量 [x, y, vx, vy]
            dt: 时间间隔
            
        Returns:
            预测状态
        """
        # x' = x + vx * dt
        # y' = y + vy * dt
        # vx' = vx
        # vy' = vy
        F = np.array([
            [1, 0, dt, 0],
            [0, 1, 0, dt],
            [0, 0, 1,  0],
            [0, 0, 0,  1]
        ])
        return F @ x
    
    def _motion_jacobian(self, x: np.ndarray, dt: float) -> np.ndarray:
        """
        运动模型的雅可比矩阵
        
        Args:
            x: 状态向量
            dt: 时间间隔
            
        Returns:
            雅可比矩阵
        """
        # ∂f/∂x
        return np.array([
            [1, 0, dt, 0],
            [0, 1, 0, dt],
            [0, 0, 1,  0],
            [0, 0, 0,  1]
        ])
    
    def _measurement_model(self, x: np.ndarray) -> np.ndarray:
        """
        观测模型 - 位置观测
        
        Args:
            x: 状态向量 [x, y, vx, vy]
            
        Returns:
            观测值 [x, y]
        """
        return x[:2]
    
    def _measurement_jacobian(self, x: np.ndarray) -> np.ndarray:
        """
        观测模型的雅可比矩阵
        
        Args:
            x: 状态向量
            
        Returns:
            雅可比矩阵
        """
        # ∂h/∂x
        return np.array([
            [1, 0, 0, 0],
            [0, 1, 0, 0]
        ])
    
    def _range_bearing_model(self, x: np.ndarray, origin: Optional[np.ndarray] = None) -> np.ndarray:
        """
        距离方位角观测模型
        
        Args:
            x: 状态向量 [x, y, vx, vy]
            origin: 参考点坐标
            
        Returns:
            [距离, 方位角]
        """
        if origin is None:
            origin_vec = np.array([0.0, 0.0])
        else:
            origin_vec = np.array(origin)
        
        dx = x[0] - origin_vec[0]
        dy = x[1] - origin_vec[1]
        
        distance = math.sqrt(dx*dx + dy*dy)
        bearing = math.atan2(dy, dx)
        
        return np.array([distance, bearing])
    
    def _range_bearing_jacobian(self, x: np.ndarray, origin: Optional[np.ndarray] = None) -> np.ndarray:
        """
        距离方位角观测模型的雅可比矩阵
        
        Args:
            x: 状态向量
            origin: 参考点坐标
            
        Returns:
            雅可比矩阵
        """
        if origin is None:
            origin_vec = np.array([0.0, 0.0])
        else:
            origin_vec = np.array(origin)
        
        dx = x[0] - origin_vec[0]
        dy = x[1] - origin_vec[1]
        r2 = dx*dx + dy*dy
        r = math.sqrt(r2) if r2 > 1e-10 else 1e-10
        
        # ∂r/∂x, ∂r/∂y
        dr_dx = dx / r
        dr_dy = dy / r
        
        # ∂θ/∂x, ∂θ/∂y
        dtheta_dx = -dy / r2
        dtheta_dy = dx / r2
        
        return np.array([
            [dr_dx, dr_dy, 0, 0],
            [dtheta_dx, dtheta_dy, 0, 0]
        ])
    
    def predict(self, dt: Optional[float] = None) -> None:
        """
        预测步骤 - 非线性模型
        
        Args:
            dt: 时间间隔(秒)，如果为None则使用配置值
        """
        try:
            if dt is None:
                dt = self.config.dt
            
            # 状态预测: x_pred = f(x)
            self.state = self._nonlinear_motion_model(self.state, dt)
            
            # 线性化雅可比矩阵
            F = self._motion_jacobian(self.state, dt)
            
            # 协方差预测: P_pred = F * P * F^T + Q
            self.state_covariance = F @ self.state_covariance @ F.T
            
            # 添加过程噪声
            Q = np.eye(self.config.state_dim) * self.config.process_noise
            self.state_covariance += Q
            
            self.stats["prediction_count"] += 1
            
        except Exception as e:
            raise Exception(f"EKF预测失败: {e}")
    
    def update(self, measurement: list, measurement_func: Optional[Callable] = None, 
              measurement_jacobian: Optional[Callable] = None, 
              measurement_noise: Optional[list] = None) -> None:
        """
        更新步骤 - 非线性观测模型
        
        Args:
            measurement: 观测向量
            measurement_func: 观测模型函数 h(x)
            measurement_jacobian: 观测模型雅可比函数 ∂h/∂x
            measurement_noise: 观测噪声协方差
        """
        try:
            z = np.array(measurement)
            
            # 使用默认观测模型
            if measurement_func is None:
                measurement_func = self._measurement_model
            
            if measurement_jacobian is None:
                measurement_jacobian = self._measurement_jacobian
            
            if measurement_noise is None:
                R = np.eye(len(measurement)) * self.config.measurement_noise
            else:
                R = np.array(measurement_noise)
            
            # 线性化观测矩阵
            H = measurement_jacobian(self.state)
            
            # 观测预测: z_pred = h(x_pred)
            z_pred = np.array(measurement_func(self.state))
            
            # 创新(残差): y = z - h(x_pred)
            y = z - z_pred
            
            # 创新协方差: S = H * P_pred * H^T + R
            S = H @ self.state_covariance @ H.T + R
            
            # 卡尔曼增益: K = P_pred * H^T * S^-1
            try:
                S_inv = np.linalg.inv(S)
            except np.linalg.LinAlgError:
                # 如果矩阵奇异，使用伪逆
                S_inv = np.linalg.pinv(S)
                
            K = self.state_covariance @ H.T @ S_inv
            
            # 状态更新: x = x_pred + K * y
            self.state = self.state + K @ y
            
            # 协方差更新: P = (I - K * H) * P_pred
            I = np.eye(self.config.state_dim)
            self.state_covariance = (I - K @ H) @ self.state_covariance
            
            # 更新统计信息
            self.stats["update_count"] += 1
            self.stats["last_update_time"] = time.time()
            self.stats["average_uncertainty"] = np.trace(self.state_covariance) / self.config.state_dim
            
        except Exception as e:
            raise Exception(f"EKF更新失败: {e}")
    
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
                
                self.update(measurement, None, None, measurement_noise.tolist())
            
            return self._to_fused_state(gps_data, True, False, True)
            
        except Exception as e:
            raise Exception(f"GPS测量处理失败: {e}")
    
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
