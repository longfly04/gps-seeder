"""
坐标系转换模块
提供GPS坐标、UTM坐标、平面坐标等之间的转换
"""
from typing import Optional, Tuple, List, Dict, Any
from dataclasses import dataclass
import math
import time


@dataclass
class CoordinatePoint:
    """坐标点"""
    x: float
    y: float
    z: float = 0.0  # 高程
    timestamp: Optional[float] = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = time.time()
    
    def to_tuple(self) -> Tuple[float, float, float]:
        """转换为元组"""
        return (self.x, self.y, self.z)
    
    def distance_to(self, other: 'CoordinatePoint') -> float:
        """计算到另一个点的距离"""
        dx = self.x - other.x
        dy = self.y - other.y
        dz = self.z - other.z
        return math.sqrt(dx*dx + dy*dy + dz*dz)
    
    def bearing_to(self, other: 'CoordinatePoint') -> float:
        """计算到另一个点的方位角(度)"""
        dx = other.x - self.x
        dy = other.y - self.y
        bearing = math.atan2(dy, dx)
        return (math.degrees(bearing) + 360) % 360


@dataclass
class GPSCoordinate:
    """GPS坐标"""
    latitude: float   # 纬度(度)
    longitude: float  # 经度(度)
    altitude: float = 0.0  # 高程(米)
    timestamp: Optional[float] = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = time.time()
    
    def to_dict(self) -> Dict[str, float]:
        """转换为字典"""
        return {
            "latitude": self.latitude,
            "longitude": self.longitude,
            "altitude": self.altitude,
            "timestamp": self.timestamp or 0.0,
        }


class CoordinateTransform:
    """坐标系转换类"""
    
    # 地球参数
    WGS84_A = 6378137.0  # 长半轴
    WGS84_F = 1/298.257223563  # 扁率
    WGS84_B = WGS84_A * (1 - WGS84_F)  # 短半轴
    WGS84_E2 = 2*WGS84_F - WGS84_F*WGS84_F  # 第一偏心率的平方
    
    # UTM带号范围
    UTM_ZONE_MIN = 1
    UTM_ZONE_MAX = 60
    
    # 中国区域的大致UTM带号
    CHINA_UTM_ZONES = {
        "west": 43,    # 西部
        "central": 45, # 中部
        "east": 47,    # 东部
    }
    
    @staticmethod
    def wgs84_to_utm(gps_coord: GPSCoordinate, zone_number: Optional[int] = None) -> CoordinatePoint:
        """
        WGS84坐标转UTM坐标
        
        Args:
            gps_coord: GPS坐标
            zone_number: UTM带号，如果为None则自动计算
            
        Returns:
            UTM坐标点
        """
        lat = math.radians(gps_coord.latitude)
        lon = math.radians(gps_coord.longitude)
        
        # 自动计算UTM带号
        if zone_number is None:
            zone_number = CoordinateTransform._calculate_utm_zone(gps_coord.longitude)
        
        # 计算中央子午线经度
        lon0 = math.radians((zone_number - 1) * 6 - 180 + 3)
        
        # 投影参数
        N = CoordinateTransform.WGS84_A / math.sqrt(1 - CoordinateTransform.WGS84_E2 * math.sin(lat)**2)
        T = math.tan(lat)**2
        C = CoordinateTransform.WGS84_E2 * math.cos(lat)**2 / (1 - CoordinateTransform.WGS84_E2)
        A = math.cos(lat) * (lon - lon0)
        
        # M参数(WGS84椭球面子午线弧长)
        e = math.sqrt(CoordinateTransform.WGS84_E2)
        M = CoordinateTransform.WGS84_A * ((1 - CoordinateTransform.WGS84_E2/4 - 3*CoordinateTransform.WGS84_E2**2/64) * lat
                                           - (3*CoordinateTransform.WGS84_E2/8 + 3*CoordinateTransform.WGS84_E2**2/32) * math.sin(2*lat)
                                           + (15*CoordinateTransform.WGS84_E2**2/256) * math.sin(4*lat))
        M0 = 0.0  # 赤道处的M值
        
        # UTM坐标计算
        x = CoordinateTransform.WGS84_A * A + N * math.tan(lat) * (A*A/2 + 
                            (5 - T + 9*C + 4*C*C) * A**4/24 + 
                            (61 - 58*T + T*T + 600*C - 330*e**2) * A**6/720)
        
        y = N * (A + (1 - T + C) * A**3/6 + 
                 (5 - 18*T + T*T + 72*C - 58*e**2) * A**5/120) + M - M0
        
        # 应用比例因子和假东距
        k0 = 0.9996
        x = x * k0 + 500000.0  # 东偏移量
        
        # 北半球为正，南半球为负
        if gps_coord.latitude < 0:
            y = y * k0 + 10000000.0  # 南偏移量
        else:
            y = y * k0
        
        return CoordinatePoint(
            x=x,
            y=y,
            z=gps_coord.altitude,
            timestamp=gps_coord.timestamp
        )
    
    @staticmethod
    def utm_to_wgs84(utm_coord: CoordinatePoint, zone_number: int, 
                    is_southern_hemisphere: bool = False) -> GPSCoordinate:
        """
        UTM坐标转WGS84坐标
        
        Args:
            utm_coord: UTM坐标点
            zone_number: UTM带号
            is_southern_hemisphere: 是否南半球
            
        Returns:
            GPS坐标
        """
        k0 = 0.9996
        e = math.sqrt(CoordinateTransform.WGS84_E2)
        
        # 去掉偏移量
        x = utm_coord.x - 500000.0
        y = utm_coord.y
        if is_southern_hemisphere:
            y = y - 10000000.0
        
        # 反向计算M
        M = y / k0
        
        # 第一次近似计算
        mu = M / (CoordinateTransform.WGS84_A * (1 - CoordinateTransform.WGS84_E2/4 - 3*CoordinateTransform.WGS84_E2**2/64))
        e1 = (1 - math.sqrt(1 - CoordinateTransform.WGS84_E2)) / (1 + math.sqrt(1 - CoordinateTransform.WGS84_E2))
        
        J1 = 3*e1/2 - 27*e1**3/32
        J2 = 21*e1**2/16 - 55*e1**4/32
        J3 = 151*e1**3/96
        J4 = 1097*e1**4/512
        
        fp = mu + J1*math.sin(2*mu) + J2*math.sin(4*mu) + J3*math.sin(6*mu) + J4*math.sin(8*mu)
        
        sin_fp = math.sin(fp)
        cos_fp = math.cos(fp)
        tan_fp = math.tan(fp)
        
        # 计算C1
        C1 = CoordinateTransform.WGS84_E2 * cos_fp**2 / (1 - CoordinateTransform.WGS84_E2)
        
        # 计算T1
        T1 = tan_fp**2
        
        # 计算N1
        N1 = CoordinateTransform.WGS84_A / math.sqrt(1 - CoordinateTransform.WGS84_E2 * sin_fp**2)
        
        # 计算R1
        R1 = N1 * (1 - CoordinateTransform.WGS84_E2) / (1 - CoordinateTransform.WGS84_E2 * sin_fp**2)
        
        # 计算D
        D = x / (N1 * k0)
        
        # 计算经度
        lat = fp - N1 * tan_fp / R1 * (D*D/2 - 
             (5 + 3*T1 + 10*C1 - 4*C1*C1 - 9*CoordinateTransform.WGS84_E2) * D**4/24 + 
             (61 + 90*T1 + 298*C1 + 45*T1*T1 - 252*CoordinateTransform.WGS84_E2 - 3*C1*C1) * D**6/720)
        
        lon = (D - (1 + 2*T1 + C1) * D**3/6 + 
               (5 - 2*C1 + 28*T1 - 3*C1*C1 + 8*CoordinateTransform.WGS84_E2 + 24*T1*T1) * D**5/120) / cos_fp
        
        # 转换到度数
        lat_deg = math.degrees(lat)
        lon0 = math.radians((zone_number - 1) * 6 - 180 + 3)
        lon_deg = math.degrees(lon0 + lon)
        
        return GPSCoordinate(
            latitude=lat_deg,
            longitude=lon_deg,
            altitude=utm_coord.z,
            timestamp=utm_coord.timestamp
        )
    
    @staticmethod
    def _calculate_utm_zone(longitude: float) -> int:
        """
        计算UTM带号
        
        Args:
            longitude: 经度(度)
            
        Returns:
            UTM带号
        """
        return int((longitude + 180) / 6) + 1
    
    @staticmethod
    def gps_to_local_plane(gps_coord: GPSCoordinate, reference_point: GPSCoordinate) -> CoordinatePoint:
        """
        GPS坐标转局部平面坐标(以参考点为原点)
        
        Args:
            gps_coord: 目标GPS坐标
            reference_point: 参考GPS坐标
            
        Returns:
            局部平面坐标
        """
        # 使用简化的平面投影(适用于小范围)
        lat_diff = gps_coord.latitude - reference_point.latitude
        lon_diff = gps_coord.longitude - reference_point.longitude
        
        # 转换为米(近似值)
        earth_radius = 6378137.0
        lat_meters = lat_diff * math.pi * earth_radius / 180.0
        lon_meters = lon_diff * math.pi * earth_radius * math.cos(math.radians(reference_point.latitude)) / 180.0
        
        return CoordinatePoint(
            x=lon_meters,
            y=lat_meters,
            z=gps_coord.altitude - reference_point.altitude,
            timestamp=gps_coord.timestamp
        )
    
    @staticmethod
    def local_plane_to_gps(local_coord: CoordinatePoint, reference_point: GPSCoordinate) -> GPSCoordinate:
        """
        局部平面坐标转GPS坐标
        
        Args:
            local_coord: 局部平面坐标
            reference_point: 参考GPS坐标
            
        Returns:
            GPS坐标
        """
        # 转换为度数(近似值)
        earth_radius = 6378137.0
        lat_diff = local_coord.y / (math.pi * earth_radius / 180.0)
        lon_diff = local_coord.x / (math.pi * earth_radius * math.cos(math.radians(reference_point.latitude)) / 180.0)
        
        return GPSCoordinate(
            latitude=reference_point.latitude + lat_diff,
            longitude=reference_point.longitude + lon_diff,
            altitude=reference_point.altitude + local_coord.z,
            timestamp=local_coord.timestamp
        )
    
    @staticmethod
    def calculate_distance(gps1: GPSCoordinate, gps2: GPSCoordinate) -> float:
        """
        计算两个GPS坐标之间的距离(Haversine公式)
        
        Args:
            gps1: GPS坐标1
            gps2: GPS坐标2
            
        Returns:
            距离(米)
        """
        lat1, lon1 = math.radians(gps1.latitude), math.radians(gps1.longitude)
        lat2, lon2 = math.radians(gps2.latitude), math.radians(gps2.longitude)
        
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        
        a = math.sin(dlat/2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon/2)**2
        c = 2 * math.asin(math.sqrt(a))
        
        return CoordinateTransform.WGS84_A * c
    
    @staticmethod
    def calculate_bearing(gps1: GPSCoordinate, gps2: GPSCoordinate) -> float:
        """
        计算从GPS坐标1到GPS坐标2的方位角
        
        Args:
            gps1: 起始GPS坐标
            gps2: 目标GPS坐标
            
        Returns:
            方位角(度，0-360)
        """
        lat1, lon1 = math.radians(gps1.latitude), math.radians(gps1.longitude)
        lat2, lon2 = math.radians(gps2.latitude), math.radians(gps2.longitude)
        
        dlon = lon2 - lon1
        
        y = math.sin(dlon) * math.cos(lat2)
        x = math.cos(lat1) * math.sin(lat2) - math.sin(lat1) * math.cos(lat2) * math.cos(dlon)
        
        bearing = math.atan2(y, x)
        return (math.degrees(bearing) + 360) % 360
    
    @staticmethod
    def transform_coordinate_frame(point: CoordinatePoint, 
                                 from_frame: str, 
                                 to_frame: str,
                                 transformation_params: Optional[Dict[str, Any]] = None) -> CoordinatePoint:
        """
        通用坐标系转换
        
        Args:
            point: 源坐标点
            from_frame: 源坐标系
            to_frame: 目标坐标系
            transformation_params: 转换参数
            
        Returns:
            目标坐标系中的坐标点
        """
        if from_frame == to_frame:
            return CoordinatePoint(point.x, point.y, point.z, point.timestamp)
        
        # 处理常见坐标系转换
        if from_frame == "gps_wgs84" and to_frame == "utm":
            if transformation_params is None:
                raise ValueError("UTM转换需要带号参数")
            zone_number = transformation_params.get("zone_number", 45)
            return CoordinateTransform.wgs84_to_utm(GPSCoordinate(
                latitude=point.y, longitude=point.x, altitude=point.z, timestamp=point.timestamp
            ), zone_number)
        
        elif from_frame == "utm" and to_frame == "gps_wgs84":
            if transformation_params is None:
                raise ValueError("UTM转换需要带号参数")
            zone_number = transformation_params.get("zone_number", 45)
            is_southern = transformation_params.get("is_southern_hemisphere", False)
            gps_coord = CoordinateTransform.utm_to_wgs84(point, zone_number, is_southern)
            return CoordinatePoint(gps_coord.longitude, gps_coord.latitude, gps_coord.altitude, gps_coord.timestamp)
        
        elif from_frame == "gps_wgs84" and to_frame == "local_plane":
            if transformation_params is None:
                raise ValueError("局部平面转换需要参考点参数")
            reference = transformation_params.get("reference_point")
            if reference is None:
                raise ValueError("缺少参考点参数")
            return CoordinateTransform.gps_to_local_plane(
                GPSCoordinate(latitude=point.y, longitude=point.x, altitude=point.z, timestamp=point.timestamp),
                reference
            )
        
        elif from_frame == "local_plane" and to_frame == "gps_wgs84":
            if transformation_params is None:
                raise ValueError("局部平面转换需要参考点参数")
            reference = transformation_params.get("reference_point")
            if reference is None:
                raise ValueError("缺少参考点参数")
            gps_coord = CoordinateTransform.local_plane_to_gps(point, reference)
            return CoordinatePoint(gps_coord.longitude, gps_coord.latitude, gps_coord.altitude, gps_coord.timestamp)
        
        else:
            raise ValueError(f"不支持的坐标系转换: {from_frame} -> {to_frame}")
    
    @staticmethod
    def get_china_utm_zone(longitude: float, latitude: float) -> int:
        """
        获取中国区域的UTM带号
        
        Args:
            longitude: 经度
            latitude: 纬度
            
        Returns:
            UTM带号
        """
        # 中国经纬度范围大约为: 73°E - 135°E, 18°N - 54°N
        if 73 <= longitude <= 135 and 18 <= latitude <= 54:
            # 根据经度选择合适的带号
            if longitude < 102:
                return 43  # 西部
            elif longitude < 114:
                return 45  # 中部
            else:
                return 47  # 东部
        else:
            # 使用标准算法
            return CoordinateTransform._calculate_utm_zone(longitude)
    
    @staticmethod
    def batch_transform_coordinates(points: List[CoordinatePoint], 
                                  from_frame: str, 
                                  to_frame: str,
                                  transformation_params: Optional[Dict[str, Any]] = None) -> List[CoordinatePoint]:
        """
        批量坐标系转换
        
        Args:
            points: 坐标点列表
            from_frame: 源坐标系
            to_frame: 目标坐标系
            transformation_params: 转换参数
            
        Returns:
            转换后的坐标点列表
        """
        result = []
        for point in points:
            transformed_point = CoordinateTransform.transform_coordinate_frame(
                point, from_frame, to_frame, transformation_params
            )
            result.append(transformed_point)
        
        return result
    
    @staticmethod
    def create_transformation_matrix(rotation_angles: Tuple[float, float, float] = (0.0, 0.0, 0.0),
                                   translation: Tuple[float, float, float] = (0.0, 0.0, 0.0),
                                   scale: float = 1.0) -> List[List[float]]:
        """
        创建坐标系转换矩阵(仿射变换)
        
        Args:
            rotation_angles: 旋转角(弧度) (rx, ry, rz)
            translation: 平移向量 (tx, ty, tz)
            scale: 缩放因子
            
        Returns:
            4x4转换矩阵
        """
        rx, ry, rz = rotation_angles
        tx, ty, tz = translation
        
        # 旋转矩阵
        cos_rx, sin_rx = math.cos(rx), math.sin(rx)
        cos_ry, sin_ry = math.cos(ry), math.sin(ry)
        cos_rz, sin_rz = math.cos(rz), math.sin(rz)
        
        # Z-Y-X欧拉角旋转矩阵
        R = [
            [cos_ry * cos_rz, -cos_ry * sin_rz, sin_ry, 0],
            [cos_rx * sin_rz + sin_rx * sin_ry * cos_rz, 
             cos_rx * cos_rz - sin_rx * sin_ry * sin_rz, 
             -sin_rx * cos_ry, 0],
            [sin_rx * sin_rz - cos_rx * sin_ry * cos_rz, 
             sin_rx * cos_rz + cos_rx * sin_ry * sin_rz, 
             cos_rx * cos_ry, 0],
            [0, 0, 0, 1]
        ]
        
        # 缩放和平移
        for i in range(3):
            for j in range(3):
                R[i][j] *= scale
            R[i][3] = translation[i]
        
        return R
    
    @staticmethod
    def apply_transformation(point: CoordinatePoint, transformation_matrix: List[List[float]]) -> CoordinatePoint:
        """
        应用转换矩阵
        
        Args:
            point: 源坐标点
            transformation_matrix: 4x4转换矩阵
            
        Returns:
            转换后的坐标点
        """
        # 齐次坐标
        x, y, z = point.x, point.y, point.z
        w = 1.0
        
        # 矩阵乘法
        x_new = transformation_matrix[0][0] * x + transformation_matrix[0][1] * y + transformation_matrix[0][2] * z + transformation_matrix[0][3] * w
        y_new = transformation_matrix[1][0] * x + transformation_matrix[1][1] * y + transformation_matrix[1][2] * z + transformation_matrix[1][3] * w
        z_new = transformation_matrix[2][0] * x + transformation_matrix[2][1] * y + transformation_matrix[2][2] * z + transformation_matrix[2][3] * w
        
        return CoordinatePoint(x_new, y_new, z_new, point.timestamp)


# 便利函数
def wgs84_to_utm(latitude: float, longitude: float, altitude: float = 0.0, 
                 zone_number: Optional[int] = None) -> CoordinatePoint:
    """
    便利函数：WGS84转UTM
    
    Args:
        latitude: 纬度
        longitude: 经度
        altitude: 高程
        zone_number: UTM带号
        
    Returns:
        UTM坐标点
    """
    gps_coord = GPSCoordinate(latitude, longitude, altitude)
    return CoordinateTransform.wgs84_to_utm(gps_coord, zone_number)


def utm_to_wgs84(x: float, y: float, z: float = 0.0, 
                 zone_number: int = 45, is_southern_hemisphere: bool = False) -> GPSCoordinate:
    """
    便利函数：UTM转WGS84
    
    Args:
        x: UTM东坐标
        y: UTM北坐标
        z: UTM高程
        zone_number: UTM带号
        is_southern_hemisphere: 是否南半球
        
    Returns:
        GPS坐标
    """
    utm_coord = CoordinatePoint(x, y, z)
    return CoordinateTransform.utm_to_wgs84(utm_coord, zone_number, is_southern_hemisphere)


def gps_distance(latitude1: float, longitude1: float, 
                latitude2: float, longitude2: float) -> float:
    """
    便利函数：计算GPS坐标距离
    
    Args:
        latitude1, longitude1: 第一个GPS坐标
        latitude2, longitude2: 第二个GPS坐标
        
    Returns:
        距离(米)
    """
    gps1 = GPSCoordinate(latitude1, longitude1)
    gps2 = GPSCoordinate(latitude2, longitude2)
    return CoordinateTransform.calculate_distance(gps1, gps2)


def gps_bearing(latitude1: float, longitude1: float,
               latitude2: float, longitude2: float) -> float:
    """
    便利函数：计算GPS坐标方位角
    
    Args:
        latitude1, longitude1: 起始GPS坐标
        latitude2, longitude2: 目标GPS坐标
        
    Returns:
        方位角(度)
    """
    gps1 = GPSCoordinate(latitude1, longitude1)
    gps2 = GPSCoordinate(latitude2, longitude2)
    return CoordinateTransform.calculate_bearing(gps1, gps2)