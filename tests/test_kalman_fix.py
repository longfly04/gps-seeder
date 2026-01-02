#!/usr/bin/env python3
"""
简单的测试脚本，验证KalmanFilter的Q矩阵问题是否已修复
"""
import sys
import os

# 添加项目根目录到Python路径
sys.path.insert(0, os.getcwd())

from src.fusion.kalman_filter import KalmanFilter, KalmanFilterConfig

def test_kalman_filter():
    """测试KalmanFilter的基本功能"""
    print("测试KalmanFilter初始化...")
    
    # 创建配置
    config = KalmanFilterConfig(
        process_noise=0.1,
        measurement_noise=1.0,
        initial_uncertainty=1.0,
        dt=0.02
    )
    
    # 创建滤波器
    filter_obj = KalmanFilter(config)
    
    # 检查Q矩阵是否存在
    print(f"Q矩阵是否存在: {hasattr(filter_obj, 'Q')}")
    if hasattr(filter_obj, 'Q'):
        print(f"Q矩阵形状: {len(filter_obj.Q)}x{len(filter_obj.Q[0])}")
        print(f"Q矩阵内容: {filter_obj.Q}")
    
    # 测试predict方法
    print("\n测试predict方法...")
    try:
        filter_obj.predict()
        print("predict方法调用成功")
    except Exception as e:
        print(f"predict方法失败: {e}")
        return False
    
    # 测试reset方法
    print("\n测试reset方法...")
    try:
        filter_obj.reset()
        print("reset方法调用成功")
        
        # 再次检查Q矩阵
        print(f"reset后Q矩阵是否存在: {hasattr(filter_obj, 'Q')}")
        if hasattr(filter_obj, 'Q'):
            print(f"reset后Q矩阵内容: {filter_obj.Q}")
        
    except Exception as e:
        print(f"reset方法失败: {e}")
        return False
    
    print("\n所有测试通过！")
    return True

if __name__ == "__main__":
    test_kalman_filter()