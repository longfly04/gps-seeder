"""
数学工具模块
"""
import math
from typing import List, Tuple, Optional, Union


def clamp(value: float, min_val: float, max_val: float) -> float:
    """
    限制数值范围
    
    Args:
        value: 输入值
        min_val: 最小值
        max_val: 最大值
        
    Returns:
        限制后的值
    """
    return max(min_val, min(value, max_val))


def lerp(a: float, b: float, t: float) -> float:
    """
    线性插值
    
    Args:
        a: 起始值
        b: 结束值
        t: 插值因子 (0-1)
        
    Returns:
        插值结果
    """
    return a + (b - a) * clamp(t, 0.0, 1.0)


def normalize_angle(angle: float) -> float:
    """
    归一化角度到[-π, π]
    
    Args:
        angle: 输入角度(弧度)
        
    Returns:
        归一化后的角度
    """
    while angle > math.pi:
        angle -= 2 * math.pi
    while angle < -math.pi:
        angle += 2 * math.pi
    return angle


def normalize_angle_deg(angle: float) -> float:
    """
    归一化角度到[-180, 180]度
    
    Args:
        angle: 输入角度(度)
        
    Returns:
        归一化后的角度
    """
    while angle > 180.0:
        angle -= 360.0
    while angle < -180.0:
        angle += 360.0
    return angle


def calculate_distance(p1: Tuple[float, float], p2: Tuple[float, float]) -> float:
    """
    计算两点之间的欧氏距离
    
    Args:
        p1: 第一点坐标 (x1, y1)
        p2: 第二点坐标 (x2, y2)
        
    Returns:
        两点之间的距离
    """
    dx = p2[0] - p1[0]
    dy = p2[1] - p1[1]
    return math.sqrt(dx * dx + dy * dy)


def calculate_bearing(p1: Tuple[float, float], p2: Tuple[float, float]) -> float:
    """
    计算从p1到p2的方位角(弧度)
    
    Args:
        p1: 起始点坐标 (x1, y1)
        p2: 目标点坐标 (x2, y2)
        
    Returns:
        方位角(弧度，0为北向，顺时针)
    """
    dx = p2[0] - p1[0]
    dy = p2[1] - p1[1]
    return math.atan2(dx, dy)


def calculate_bearing_deg(p1: Tuple[float, float], p2: Tuple[float, float]) -> float:
    """
    计算从p1到p2的方位角(度)
    
    Args:
        p1: 起始点坐标 (x1, y1)
        p2: 目标点坐标 (x2, y2)
        
    Returns:
        方位角(度，0为北向，顺时针)
    """
    return math.degrees(calculate_bearing(p1, p2))


def median_filter(data: List[float], window_size: int) -> List[float]:
    """
    中值滤波
    
    Args:
        data: 输入数据列表
        window_size: 窗口大小
        
    Returns:
        滤波后的数据列表
    """
    if window_size <= 0 or len(data) == 0:
        return data.copy()
    
    # 确保窗口大小为奇数
    if window_size % 2 == 0:
        window_size += 1
    
    half_window = window_size // 2
    result = []
    
    for i in range(len(data)):
        start = max(0, i - half_window)
        end = min(len(data), i + half_window + 1)
        window = data[start:end]
        window.sort()
        
        if len(window) % 2 == 1:
            # 奇数个元素，取中值
            result.append(window[len(window) // 2])
        else:
            # 偶数个元素，取中间两个的平均值
            mid = len(window) // 2
            result.append((window[mid - 1] + window[mid]) / 2.0)
    
    return result


def moving_average(data: List[float], window_size: int) -> List[float]:
    """
    移动平均滤波
    
    Args:
        data: 输入数据列表
        window_size: 窗口大小
        
    Returns:
        滤波后的数据列表
    """
    if window_size <= 0 or len(data) == 0:
        return data.copy()
    
    result = []
    
    for i in range(len(data)):
        start = max(0, i - window_size + 1)
        window = data[start:i + 1]
        result.append(sum(window) / len(window))
    
    return result


def low_pass_filter(current_value: float, previous_value: float, alpha: float) -> float:
    """
    低通滤波
    
    Args:
        current_value: 当前值
        previous_value: 上一时刻的滤波值
        alpha: 滤波系数 (0-1，越小滤波效果越强)
        
    Returns:
        滤波后的值
    """
    alpha = clamp(alpha, 0.0, 1.0)
    return alpha * current_value + (1 - alpha) * previous_value


def angle_difference(angle1: float, angle2: float) -> float:
    """
    计算两个角度之间的差值(弧度)
    
    Args:
        angle1: 第一个角度
        angle2: 第二个角度
        
    Returns:
        角度差值(-π到π)
    """
    diff = normalize_angle(angle1 - angle2)
    return diff


def angle_difference_deg(angle1: float, angle2: float) -> float:
    """
    计算两个角度之间的差值(度)
    
    Args:
        angle1: 第一个角度
        angle2: 第二个角度
        
    Returns:
        角度差值(-180到180)
    """
    diff = normalize_angle_deg(angle1 - angle2)
    return diff


def calculate_circle_area(radius: float) -> float:
    """
    计算圆的面积
    
    Args:
        radius: 半径
        
    Returns:
        圆的面积
    """
    return math.pi * radius * radius


def calculate_circle_circumference(radius: float) -> float:
    """
    计算圆的周长
    
    Args:
        radius: 半径
        
    Returns:
        圆的周长
    """
    return 2 * math.pi * radius


def calculate_ellipse_area(a: float, b: float) -> float:
    """
    计算椭圆的面积
    
    Args:
        a: 长半轴
        b: 短半轴
        
    Returns:
        椭圆的面积
    """
    return math.pi * a * b


def calculate_polygon_area(points: List[Tuple[float, float]]) -> float:
    """
    使用Shoelace公式计算多边形面积
    
    Args:
        points: 多边形顶点坐标列表
        
    Returns:
        多边形面积
    """
    if len(points) < 3:
        return 0.0
    
    area = 0.0
    n = len(points)
    
    for i in range(n):
        j = (i + 1) % n
        area += points[i][0] * points[j][1]
        area -= points[j][0] * points[i][1]
    
    return abs(area) / 2.0


def calculate_polygon_centroid(points: List[Tuple[float, float]]) -> Tuple[float, float]:
    """
    计算多边形质心
    
    Args:
        points: 多边形顶点坐标列表
        
    Returns:
        质心坐标
    """
    if len(points) < 3:
        return (0.0, 0.0)
    
    area = calculate_polygon_area(points)
    if abs(area) < 1e-10:
        return (0.0, 0.0)
    
    cx = 0.0
    cy = 0.0
    n = len(points)
    
    for i in range(n):
        j = (i + 1) % n
        cross = points[i][0] * points[j][1] - points[j][0] * points[i][1]
        cx += (points[i][0] + points[j][0]) * cross
        cy += (points[i][1] + points[j][1]) * cross
    
    cx /= (6.0 * area)
    cy /= (6.0 * area)
    
    return (cx, cy)


def point_in_polygon(point: Tuple[float, float], polygon: List[Tuple[float, float]]) -> bool:
    """
    判断点是否在多边形内部(射线法)
    
    Args:
        point: 待判断的点坐标
        polygon: 多边形顶点坐标列表
        
    Returns:
        True如果点在多边形内部，否则False
    """
    x, y = point
    n = len(polygon)
    inside = False
    
    p1x, p1y = polygon[0]
    for i in range(1, n + 1):
        p2x, p2y = polygon[i % n]
        if y > min(p1y, p2y):
            if y <= max(p1y, p2y):
                if x <= max(p1x, p2x):
                    xinters = 0.0
                    if p1y != p2y:
                        xinters = (y - p1y) * (p2x - p1x) / (p2y - p1y) + p1x
                    if p1x == p2x or x <= xinters:
                        inside = not inside
        p1x, p1y = p2x, p2y
    
    return inside


def calculate_polygon_perimeter(points: List[Tuple[float, float]]) -> float:
    """
    计算多边形周长
    
    Args:
        points: 多边形顶点坐标列表
        
    Returns:
        多边形周长
    """
    if len(points) < 2:
        return 0.0
    
    perimeter = 0.0
    n = len(points)
    
    for i in range(n):
        j = (i + 1) % n
        perimeter += calculate_distance(points[i], points[j])
    
    return perimeter


def interpolate_linear(x: float, x1: float, y1: float, x2: float, y2: float) -> float:
    """
    线性插值
    
    Args:
        x: 插值点x坐标
        x1, y1: 第一个控制点
        x2, y2: 第二个控制点
        
    Returns:
        插值结果y值
    """
    if abs(x2 - x1) < 1e-10:
        return y1
    
    t = (x - x1) / (x2 - x1)
    return lerp(y1, y2, t)


def interpolate_cubic_hermite(x: float, x0: float, y0: float, m0: float,
                             x1: float, y1: float, m1: float) -> float:
    """
    三次Hermite插值
    
    Args:
        x: 插值点
        x0, y0, m0: 第一个点的坐标和导数
        x1, y1, m1: 第二个点的坐标和导数
        
    Returns:
        插值结果
    """
    h = x1 - x0
    if abs(h) < 1e-10:
        return y0
    
    t = (x - x0) / h
    t2 = t * t
    t3 = t2 * t
    
    h00 = 2 * t3 - 3 * t2 + 1
    h10 = t3 - 2 * t2 + t
    h01 = -2 * t3 + 3 * t2
    h11 = t3 - t2
    
    return h00 * y0 + h10 * h * m0 + h01 * y1 + h11 * h * m1


def calculate_std_deviation(data: List[float]) -> float:
    """
    计算标准差
    
    Args:
        data: 数据列表
        
    Returns:
        标准差
    """
    if len(data) < 2:
        return 0.0
    
    mean = sum(data) / len(data)
    variance = sum((x - mean) ** 2 for x in data) / (len(data) - 1)
    return math.sqrt(variance)


def calculate_variance(data: List[float]) -> float:
    """
    计算方差
    
    Args:
        data: 数据列表
        
    Returns:
        方差
    """
    if len(data) < 2:
        return 0.0
    
    mean = sum(data) / len(data)
    return sum((x - mean) ** 2 for x in data) / (len(data) - 1)


def calculate_correlation(x: List[float], y: List[float]) -> float:
    """
    计算两个序列的相关系数
    
    Args:
        x: 第一个序列
        y: 第二个序列
        
    Returns:
        相关系数(-1到1)
    """
    if len(x) != len(y) or len(x) < 2:
        return 0.0
    
    n = len(x)
    mean_x = sum(x) / n
    mean_y = sum(y) / n
    
    numerator = sum((x[i] - mean_x) * (y[i] - mean_y) for i in range(n))
    sum_sq_x = sum((x[i] - mean_x) ** 2 for i in range(n))
    sum_sq_y = sum((y[i] - mean_y) ** 2 for i in range(n))
    
    denominator = math.sqrt(sum_sq_x * sum_sq_y)
    
    if denominator < 1e-10:
        return 0.0
    
    return numerator / denominator


def debounce(value: float, previous_value: float, threshold: float) -> float:
    """
    防抖处理
    
    Args:
        value: 当前值
        previous_value: 上一时刻的值
        threshold: 变化阈值
        
    Returns:
        防抖后的值
    """
    if abs(value - previous_value) < threshold:
        return previous_value
    return value


def smooth_transition(current: float, target: float, speed: float, dt: float) -> float:
    """
    平滑过渡
    
    Args:
        current: 当前值
        target: 目标值
        speed: 过渡速度(1/秒)
        dt: 时间间隔(秒)
        
    Returns:
        过渡后的值
    """
    delta = target - current
    max_change = speed * dt
    
    if abs(delta) <= max_change:
        return target
    
    return current + math.copysign(max_change, delta)


def wrap_angle_pi(angle: float) -> float:
    """
    角度包装到[-π, π]
    
    Args:
        angle: 输入角度(弧度)
        
    Returns:
        包装后的角度
    """
    return normalize_angle(angle)


def wrap_angle_2pi(angle: float) -> float:
    """
    角度包装到[0, 2π]
    
    Args:
        angle: 输入角度(弧度)
        
    Returns:
        包装后的角度
    """
    while angle < 0:
        angle += 2 * math.pi
    while angle >= 2 * math.pi:
        angle -= 2 * math.pi
    return angle


def wrap_angle_deg_180(angle: float) -> float:
    """
    角度包装到[-180, 180]度
    
    Args:
        angle: 输入角度(度)
        
    Returns:
        包装后的角度
    """
    return normalize_angle_deg(angle)


def wrap_angle_deg_360(angle: float) -> float:
    """
    角度包装到[0, 360]度
    
    Args:
        angle: 输入角度(度)
        
    Returns:
        包装后的角度
    """
    while angle < 0:
        angle += 360.0
    while angle >= 360.0:
        angle -= 360.0
    return angle


def is_valid_number(value: Union[int, float]) -> bool:
    """
    检查数值是否有效
    
    Args:
        value: 待检查的数值
        
    Returns:
        True如果数值有效，否则False
    """
    return not (math.isnan(value) or math.isinf(value))


def safe_divide(numerator: float, denominator: float, default: float = 0.0) -> float:
    """
    安全除法
    
    Args:
        numerator: 分子
        denominator: 分母
        default: 默认值
        
    Returns:
        除法结果或默认值
    """
    if abs(denominator) < 1e-10 or math.isnan(denominator) or math.isinf(denominator):
        return default
    return numerator / denominator


def factorial(n: int) -> int:
    """
    计算阶乘
    
    Args:
        n: 非负整数
        
    Returns:
        n的阶乘
    """
    if n < 0:
        raise ValueError("阶乘只能计算非负整数")
    if n <= 1:
        return 1
    result = 1
    for i in range(2, n + 1):
        result *= i
    return result


def combination(n: int, k: int) -> int:
    """
    计算组合数 C(n,k)
    
    Args:
        n: 总数
        k: 选择数
        
    Returns:
        组合数
    """
    if k < 0 or k > n:
        return 0
    if k == 0 or k == n:
        return 1
    
    k = min(k, n - k)
    result = 1
    for i in range(k):
        result = result * (n - i) // (i + 1)
    return result