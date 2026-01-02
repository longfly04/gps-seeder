
import unittest
import time
import numpy as np
from src.fusion.kalman_filter import KalmanFilter, KalmanFilterConfig
from src.fusion.ekf import ExtendedKalmanFilter, EKFConfig

class TestFusionPerformance(unittest.TestCase):
    def test_kalman_filter_performance(self):
        config = KalmanFilterConfig()
        kf = KalmanFilter(config)
        
        start_time = time.time()
        iterations = 1000
        
        for _ in range(iterations):
            kf.predict()
            kf.update([1.0, 1.0])
            
        end_time = time.time()
        duration = end_time - start_time
        
        print(f"\nKalman Filter {iterations} iterations took {duration:.4f} seconds")
        self.assertLess(duration, 1.0, "Kalman Filter is too slow")
        
        state = kf.get_state()
        self.assertEqual(len(state), 4)
        self.assertTrue(isinstance(state, list))

    def test_ekf_performance(self):
        config = EKFConfig()
        ekf = ExtendedKalmanFilter(config)
        
        start_time = time.time()
        iterations = 1000
        
        for _ in range(iterations):
            ekf.predict()
            ekf.update([1.0, 1.0])
            
        end_time = time.time()
        duration = end_time - start_time
        
        print(f"\nEKF {iterations} iterations took {duration:.4f} seconds")
        self.assertLess(duration, 1.0, "EKF is too slow")
        
        state = ekf.get_state()
        self.assertEqual(len(state), 4)
        self.assertTrue(isinstance(state, list))

if __name__ == '__main__':
    unittest.main()
