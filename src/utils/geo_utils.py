"""
地理工具模块
"""
import math
from typing import Tuple, List, Optional


# 地球参数
WGS84_A = 6378137.0  # 长半轴 (米)
WGS84_B = 6356752.314245  # 短半轴 (米)
WGS84_E2 = 0.00669437999014  # 第一偏心率的平方
WGS84_F = 1/298.257223563  # 扁率


def haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    使用Haversine公式计算两点之间的球面距离
    
    Args:
        lat1, lon1: 第一个点的纬度、经度(度)
        lat2, lon2: 第二个点的纬度、经度(度)
        
    Returns:
        两点之间的距离(米)
    """
    # 转换为弧度
    lat1_rad = math.radians(lat1)
    lon1_rad = math.radians(lon1)
    lat2_rad = math.radians(lat2)
    lon2_rad = math.radians(lon2)
    
    # Haversine公式
    dlat = lat2_rad - lat1_rad
    dlon = lon2_rad - lon1_rad
    
    a = (math.sin(dlat/2) * math.sin(dlat/2) + 
         math.cos(lat1_rad) * math.cos(lat2_rad) * 
         math.sin(dlon/2) * math.sin(dlon/2))
    
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
    
    # 地球半径使用WGS84标准
    return WGS84_A * c


def bearing(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    计算从点1到点2的方位角
    
    Args:
        lat1, lon1: 起始点纬度、经度(度)
        lat2, lon2: 目标点纬度、经度(度)
        
    Returns:
        方位角(弧度，0为北向，顺时针)
    """
    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    dlon_rad = math.radians(lon2 - lon1)
    
    y = math.sin(dlon_rad) * math.cos(lat2_rad)
    x = (math.cos(lat1_rad) * math.sin(lat2_rad) - 
         math.sin(lat1_rad) * math.cos(lat2_rad) * math.cos(dlon_rad))
    
    bearing = math.atan2(y, x)
    return bearing


def bearing_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    计算从点1到点2的方位角(度)
    
    Args:
        lat1, lon1: 起始点纬度、经度(度)
        lat2, lon2: 目标点纬度、经度(度)
        
    Returns:
        方位角(度，0为北向，顺时针)
    """
    return math.degrees(bearing(lat1, lon1, lat2, lon2))


def destination_point(lat: float, lon: float, bearing: float, distance: float) -> Tuple[float, float]:
    """
    计算目标点坐标
    
    Args:
        lat, lon: 起始点纬度、经度(度)
        bearing: 方位角(弧度)
        distance: 距离(米)
        
    Returns:
        目标点坐标 (纬度, 经度)
    """
    # 地球曲率半径
    R = WGS84_A
    
    lat_rad = math.radians(lat)
    lon_rad = math.radians(lon)
    bearing_rad = bearing
    
    new_lat_rad = math.asin(math.sin(lat_rad) * math.cos(distance/R) +
                           math.cos(lat_rad) * math.sin(distance/R) * math.cos(bearing_rad))
    
    new_lon_rad = lon_rad + math.atan2(
        math.sin(bearing_rad) * math.sin(distance/R) * math.cos(lat_rad),
        math.cos(distance/R) - math.sin(lat_rad) * math.sin(new_lat_rad))
    
    new_lat = math.degrees(new_lat_rad)
    new_lon = math.degrees(new_lon_rad)
    
    return (new_lat, new_lon)


def destination_point_deg(lat: float, lon: float, bearing_deg: float, distance: float) -> Tuple[float, float]:
    """
    计算目标点坐标(角度输入)
    
    Args:
        lat, lon: 起始点纬度、经度(度)
        bearing_deg: 方位角(度)
        distance: 距离(米)
        
    Returns:
        目标点坐标 (纬度, 经度)
    """
    bearing_rad = math.radians(bearing_deg)
    return destination_point(lat, lon, bearing_rad, distance)


def wgs84_to_utm(lat: float, lon: float, zone: Optional[int] = None) -> Tuple[float, float, int]:
    """
    WGS84坐标转UTM坐标
    
    Args:
        lat, lon: WGS84纬度、经度(度)
        zone: UTM带号(如果为None则自动计算)
        
    Returns:
        UTM坐标 (x, y, zone)
    """
    # 自动计算UTM带号
    if zone is None:
        zone = int((lon + 180.0) / 6.0) + 1
    
    # 中央子午线
    central_meridian = (zone - 1) * 6.0 - 180.0 + 3.0
    
    # 转换参数
    lat_rad = math.radians(lat)
    lon_rad = math.radians(lon)
    central_meridian_rad = math.radians(central_meridian)
    
    # 计算辅助参数
    e2 = WGS84_E2
    e = math.sqrt(e2)
    e_prime_sq = e2 / (1 - e2)
    
    N = WGS84_A / math.sqrt(1 - e2 * math.sin(lat_rad)**2)
    T = math.tan(lat_rad)**2
    C = e_prime_sq * math.cos(lat_rad)**2
    A = math.cos(lat_rad) * (lon_rad - central_meridian_rad)
    
    # 计算M(子午线弧长)
    M = WGS84_A * ((1 - e2/4 - 3*e2**2/64 - 5*e2**3/256) * lat_rad -
                   (3*e2/8 + 3*e2**2/32 + 45*e2**3/1024) * math.sin(2*lat_rad) +
                   (15*e2**2/256 + 45*e2**3/1024) * math.sin(4*lat_rad) -
                   (35*e2**3/3072) * math.sin(6*lat_rad))
    
    # 计算UTM坐标
    x = (N * (A + (1-T+C)*A**3/6 + (5-18*T+T**2+72*C-58*e_prime_sq)*A**5/120) +
         500000.0)  # 东偏移500公里
    
    y = (M + N*math.tan(lat_rad)*(A**2/2 + (5-T+9*C+4*C**2)*A**4/24 +
                                 (61-58*T+T**2+600*C-330*e_prime_sq)*A**6/720))
    
    # 北半球y坐标加10000000
    if lat < 0:
        y += 10000000.0
    
    return (x, y, zone)


def utm_to_wgs84(x: float, y: float, zone: int, hemisphere: str = 'N') -> Tuple[float, float]:
    """
    UTM坐标转WGS84坐标
    
    Args:
        x, y: UTM坐标
        zone: UTM带号
        hemisphere: 'N'北半球，'S'南半球
        
    Returns:
        WGS84坐标 (纬度, 经度)
    """
    # 中央子午线
    central_meridian = (zone - 1) * 6.0 - 180.0 + 3.0
    
    # 去除偏移
    x -= 500000.0
    if hemisphere.upper() == 'S':
        y -= 10000000.0
    
    # 转换参数
    e2 = WGS84_E2
    e = math.sqrt(e2)
    e_prime_sq = e2 / (1 - e2)
    
    M = y / 0.9996
    
    # 计算辅助参数
    mu = M / (WGS84_A * (1 - e2/4 - 3*e2**2/64 - 5*e2**3/256))
    
    e1 = (1 - math.sqrt(1 - e2)) / (1 + math.sqrt(1 - e2))
    
    J1 = (3*e1/2 - 27*e1**3/32)
    J2 = (21*e1**2/16 - 55*e1**4/32)
    J3 = (151*e1**3/96)
    J4 = (1097*e1**4/512)
    
    fp = mu + J1*math.sin(2*mu) + J2*math.sin(4*mu) + J3*math.sin(6*mu) + J4*math.sin(8*mu)
    
    sin_fp = math.sin(fp)
    cos_fp = math.cos(fp)
    tan_fp = math.tan(fp)
    
    C1 = e_prime_sq * cos_fp**2
    T1 = tan_fp**2
    N1 = WGS84_A / math.sqrt(1 - e2 * sin_fp**2)
    R1 = N1 * (1 - e2) / (1 - e2 * sin_fp**2)
    D = x / (N1 * 0.9996)
    
    # 计算纬度
    lat = fp - (N1 * tan_fp / R1) * (D**2/2 - (5 + 3*T1 + 10*C1 - 4*C1**2 - 9*e_prime_sq)*D**4/24 +
                                    (61 + 90*T1 + 298*C1 + 45*T1**2 - 252*e_prime_sq - 3*C1**2)*D**6/720)
    
    # 计算经度
    lon = (fp - (tan_fp/R1) * (D - (1 + 2*T1 + C1)*D**3/6 +
                               (5 - 2*C1 + 28*T1 - 3*C1**2 + 8*e_prime_sq + 24*T1**2)*D**5/120)) / math.cos(fp)
    
    lon += math.radians(central_meridian)
    
    return (math.degrees(lat), math.degrees(lon))


def calculate_area_polygon_wgs84(coords: List[Tuple[float, float]]) -> float:
    """
    计算WGS84坐标系下多边形的球面面积
    
    Args:
        coords: 坐标列表 [(lat, lon), ...]
        
    Returns:
        多边形面积(平方米)
    """
    if len(coords) < 3:
        return 0.0
    
    # 使用球面多边形面积公式
    area = 0.0
    n = len(coords)
    
    for i in range(n):
        j = (i + 1) % n
        lat1, lon1 = math.radians(coords[i][0]), math.radians(coords[i][1])
        lat2, lon2 = math.radians(coords[j][0]), math.radians(coords[j][1])
        
        area += (lon2 - lon1) * (2 + math.sin(lat1) + math.sin(lat2))
    
    # 地球表面积的一半
    earth_area = 4 * math.pi * WGS84_A**2
    area = abs(area) * earth_area / (8 * math.pi)
    
    return area


def calculate_perimeter_wgs84(coords: List[Tuple[float, float]]) -> float:
    """
    计算WGS84坐标系下多边形的周长
    
    Args:
        coords: 坐标列表 [(lat, lon), ...]
        
    Returns:
        多边形周长(米)
    """
    if len(coords) < 2:
        return 0.0
    
    perimeter = 0.0
    n = len(coords)
    
    for i in range(n):
        j = (i + 1) % n
        perimeter += haversine_distance(
            coords[i][0], coords[i][1],
            coords[j][0], coords[j][1]
        )
    
    return perimeter


def is_point_in_polygon_wgs84(point: Tuple[float, float], polygon: List[Tuple[float, float]]) -> bool:
    """
    判断点是否在WGS84多边形内部(射线法)
    
    Args:
        point: 待判断的点 (lat, lon)
        polygon: 多边形坐标列表
        
    Returns:
        True如果点在多边形内部，否则False
    """
    lat, lon = point
    n = len(polygon)
    inside = False
    
    p1lat, p1lon = polygon[0]
    for i in range(1, n + 1):
        p2lat, p2lon = polygon[i % n]
        if lat > min(p1lat, p2lat):
            if lat <= max(p1lat, p2lat):
                if lon <= max(p1lon, p2lon):
                    loninters = 0.0
                    if p1lat != p2lat:
                        loninters = (lat - p1lat) * (p2lon - p1lon) / (p2lat - p1lat) + p1lon
                    if p1lon == p2lon or lon <= loninters:
                        inside = not inside
        p1lat, p1lon = p2lat, p2lon
    
    return inside


def calculate_bearing_between_utm(p1: Tuple[float, float], p2: Tuple[float, float]) -> float:
    """
    计算UTM坐标系下两点间的方位角
    
    Args:
        p1: 第一点坐标 (x, y)
        p2: 第二点坐标 (x, y)
        
    Returns:
        方位角(弧度)
    """
    dx = p2[0] - p1[0]
    dy = p2[1] - p1[1]
    return math.atan2(dx, dy)


def calculate_bearing_between_utm_deg(p1: Tuple[float, float], p2: Tuple[float, float]) -> float:
    """
    计算UTM坐标系下两点间的方位角(度)
    
    Args:
        p1: 第一点坐标 (x, y)
        p2: 第二点坐标 (x, y)
        
    Returns:
        方位角(度)
    """
    return math.degrees(calculate_bearing_between_utm(p1, p2))


def wgs84_to_local(lat: float, lon: float, origin_lat: float, origin_lon: float, heading: float) -> Tuple[float, float]:
    """
    WGS84坐标转本地平面坐标系
    
    Args:
        lat, lon: WGS84坐标(度)
        origin_lat, origin_lon: 原点WGS84坐标(度)
        heading: 航向角(度，从北向东测量)
        
    Returns:
        本地坐标 (x, y)
    """
    # 计算到原点的距离和方位
    distance = haversine_distance(origin_lat, origin_lon, lat, lon)
    bearing_rad = bearing(origin_lat, origin_lon, lat, lon)
    
    # 相对航向旋转
    relative_bearing = bearing_rad - math.radians(heading)
    
    # 转换为本地坐标(北为x轴，东为y轴)
    x = distance * math.cos(relative_bearing)
    y = distance * math.sin(relative_bearing)
    
    return (x, y)


def local_to_wgs84(x: float, y: float, origin_lat: float, origin_lon: float, heading: float) -> Tuple[float, float]:
    """
    本地平面坐标转WGS84坐标
    
    Args:
        x, y: 本地坐标(米)
        origin_lat, origin_lon: 原点WGS84坐标(度)
        heading: 航向角(度，从北向东测量)
        
    Returns:
        WGS84坐标 (纬度, 经度)
    """
    # 转换为相对坐标
    distance = math.sqrt(x*x + y*y)
    relative_bearing = math.atan2(y, x)
    
    # 相对航向旋转
    absolute_bearing = relative_bearing + math.radians(heading)
    
    # 计算目标点坐标
    lat, lon = destination_point(origin_lat, origin_lon, absolute_bearing, distance)
    
    return (lat, lon)


def calculate_utm_zone(lat: float, lon: float) -> int:
    """
    计算指定经纬度对应的UTM带号
    
    Args:
        lat, lon: 纬度、经度(度)
        
    Returns:
        UTM带号
    """
    return int((lon + 180.0) / 6.0) + 1


def is_valid_wgs84_coordinate(lat: float, lon: float) -> bool:
    """
    检查WGS84坐标是否有效
    
    Args:
        lat, lon: 纬度、经度(度)
        
    Returns:
        True如果坐标有效，否则False
    """
    return (-90.0 <= lat <= 90.0) and (-180.0 <= lon <= 180.0)


def interpolate_wgs84(lat1: float, lon1: float, lat2: float, lon2: float, t: float) -> Tuple[float, float]:
    """
    WGS84坐标线性插值
    
    Args:
        lat1, lon1: 起始点坐标(度)
        lat2, lon2: 结束点坐标(度)
        t: 插值因子(0-1)
        
    Returns:
        插值点坐标 (纬度, 经度)
    """
    t = max(0.0, min(1.0, t))
    
    # 对于小距离使用平面插值
    distance = haversine_distance(lat1, lon1, lat2, lon2)
    if distance < 1000:  # 小于1公里
        # 转换为UTM插值再转回WGS84
        utm1 = wgs84_to_utm(lat1, lon1)
        utm2 = wgs84_to_utm(lat2, lon2)
        
        utm_x = utm1[0] * (1 - t) + utm2[0] * t
        utm_y = utm1[1] * (1 - t) + utm2[1] * t
        
        lat, lon = utm_to_wgs84(utm_x, utm_y, utm1[2])
        return (lat, lon)
    else:
        # 球面插值
        lat1_rad = math.radians(lat1)
        lon1_rad = math.radians(lon1)
        lat2_rad = math.radians(lat2)
        lon2_rad = math.radians(lon2)
        
        d = haversine_distance(lat1, lon1, lat2, lon2) / WGS84_A
        
        if d < 1e-10:
            return (lat1, lon1)
        
        A = math.sin((1 - t) * d) / math.sin(d)
        B = math.sin(t * d) / math.sin(d)
        
        x = A * math.cos(lat1_rad) * math.cos(lon1_rad) + B * math.cos(lat2_rad) * math.cos(lon2_rad)
        y = A * math.cos(lat1_rad) * math.sin(lon1_rad) + B * math.cos(lat2_rad) * math.sin(lon2_rad)
        z = A * math.sin(lat1_rad) + B * math.sin(lat2_rad)
        
        lat = math.degrees(math.atan2(z, math.sqrt(x*x + y*y)))
        lon = math.degrees(math.atan2(y, x))
        
        return (lat, lon)


def calculate_track_distance(coords: List[Tuple[float, float]]) -> float:
    """
    计算轨迹总距离
    
    Args:
        coords: 坐标列表 [(lat, lon), ...]
        
    Returns:
        总距离(米)
    """
    if len(coords) < 2:
        return 0.0
    
    total_distance = 0.0
    for i in range(len(coords) - 1):
        total_distance += haversine_distance(
            coords[i][0], coords[i][1],
            coords[i+1][0], coords[i+1][1]
        )
    
    return total_distance


def calculate_average_bearing(coords: List[Tuple[float, float]]) -> float:
    """
    计算轨迹平均方位角
    
    Args:
        coords: 坐标列表 [(lat, lon), ...]
        
    Returns:
        平均方位角(弧度)
    """
    if len(coords) < 2:
        return 0.0
    
    # 计算总位移
    total_dx = 0.0
    total_dy = 0.0
    
    for i in range(len(coords) - 1):
        dx = coords[i+1][1] - coords[i][1]  # 经度差(东向)
        dy = coords[i+1][0] - coords[i][0]  # 纬度差(北向)
        total_dx += dx
        total_dy += dy
    
    if abs(total_dx) < 1e-10 and abs(total_dy) < 1e-10:
        return 0.0
    
    return math.atan2(total_dx, total_dy)


def simplify_track(coords: List[Tuple[float, float]], tolerance: float) -> List[Tuple[float, float]]:
    """
    轨迹简化(Douglas-Peucker算法)
    
    Args:
        coords: 原始坐标列表
        tolerance: 容差(米)
        
    Returns:
        简化后的坐标列表
    """
    if len(coords) <= 2:
        return coords.copy()
    
    # 找到距离直线最远的点
    max_distance = 0.0
    max_index = 0
    
    start = coords[0]
    end = coords[-1]
    
    for i in range(1, len(coords) - 1):
        distance = point_to_line_distance(coords[i], start, end)
        if distance > max_distance:
            max_distance = distance
            max_index = i
    
    # 如果最大距离大于容差，递归简化
    if max_distance > tolerance:
        left = simplify_track(coords[:max_index + 1], tolerance)
        right = simplify_track(coords[max_index:], tolerance)
        return left[:-1] + right
    else:
        return [start, end]


def point_to_line_distance(point: Tuple[float, float], 
                          line_start: Tuple[float, float], 
                          line_end: Tuple[float, float]) -> float:
    """
    计算点到直线的距离(球面)
    
    Args:
        point: 目标点
        line_start, line_end: 直线两端点
        
    Returns:
        距离(米)
    """
    # 转换为UTM计算距离
    utm_point = wgs84_to_utm(point[0], point[1])
    utm_start = wgs84_to_utm(line_start[0], line_start[1])
    utm_end = wgs84_to_utm(line_end[0], line_end[1])
    
    # 计算点到直线的距离
    x0, y0 = utm_point[0], utm_point[1]
    x1, y1 = utm_start[0], utm_start[1]
    x2, y2 = utm_end[0], utm_end[1]
    
    A = y2 - y1
    B = x1 - x2
    C = x2*y1 - x1*y2
    
    distance = abs(A*x0 + B*y0 + C) / math.sqrt(A*A + B*B)
    
    return distance