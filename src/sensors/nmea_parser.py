"""
NMEA协议解析模块
"""
import re
import math
from typing import Optional, Dict, Any
from datetime import datetime

from ..models.gps_data import GPSData, GPSQuality, RTKStatus
from ..core.exceptions import GNSSError, handle_exception
from ..core.constants import *


class NMEAParser:
    """NMEA协议解析器"""
    
    def __init__(self):
        """初始化NMEA解析器"""
        self.last_gps_data = None
        self.message_counts = {
            "GGA": 0,
            "RMC": 0,
            "VTG": 0,
            "GSA": 0,
            "GSV": 0,
            "invalid": 0
        }
    
    def parse(self, sentence: str) -> Optional[GPSData]:
        """
        解析NMEA语句
        
        Args:
            sentence: NMEA语句
            
        Returns:
            GPS数据或None
        """
        if not sentence or not sentence.startswith('$'):
            return None
        
        try:
            # 移除校验和
            sentence = self._remove_checksum(sentence)
            
            # 解析语句类型
            if sentence.startswith('$GPGGA') or sentence.startswith('$GNGGA'):
                self.message_counts["GGA"] += 1
                return self._parse_gga(sentence)
            elif sentence.startswith('$GPRMC') or sentence.startswith('$GNRMC'):
                self.message_counts["RMC"] += 1
                return self._parse_rmc(sentence)
            elif sentence.startswith('$GPVTG') or sentence.startswith('$GNVTG'):
                self.message_counts["VTG"] += 1
                return self._parse_vtg(sentence)
            elif sentence.startswith('$GPGSA') or sentence.startswith('$GNGSA'):
                self.message_counts["GSA"] += 1
                return self._parse_gsa(sentence)
            elif sentence.startswith('$GPGSV') or sentence.startswith('$GNGSV'):
                self.message_counts["GSV"] += 1
                return self._parse_gsv(sentence)
            else:
                self.message_counts["invalid"] += 1
                return None
                
        except Exception as e:
            self.message_counts["invalid"] += 1
            raise handle_exception(e, "NMEA解析")
    
    def _remove_checksum(self, sentence: str) -> str:
        """
        移除校验和
        
        Args:
            sentence: NMEA语句
            
        Returns:
            移除校验和后的语句
        """
        if '*' in sentence:
            return sentence[:sentence.index('*')]
        return sentence
    
    def _parse_gga(self, sentence: str) -> Optional[GPSData]:
        """
        解析GGA语句 - 全球定位系统定位数据
        
        Args:
            sentence: GGA语句
            
        Returns:
            GPS数据或None
        """
        try:
            parts = sentence.split(',')
            if len(parts) < 15:
                return None
            
            # 解析时间
            timestamp_str = parts[1]
            timestamp = self._parse_timestamp(timestamp_str)
            
            # 解析纬度
            latitude = self._parse_latitude(parts[2], parts[3])
            if latitude is None:
                return None
            
            # 解析经度
            longitude = self._parse_longitude(parts[4], parts[5])
            if longitude is None:
                return None
            
            # 解析定位质量
            quality = self._parse_gps_quality(parts[6])
            
            # 解析卫星数量
            satellite_count = self._parse_int(parts[7], 0)
            
            # 解析水平精度因子
            hdop = self._parse_float(parts[8], 99.0)
            
            # 解析海拔高度
            altitude = self._parse_float(parts[9], 0.0)
            altitude_units = parts[10] if len(parts) > 10 else 'M'
            
            # 解析大地水准面高度
            geoid_height = 0.0
            if len(parts) > 12:
                geoid_height = self._parse_float(parts[12], 0.0)
            
            # 创建GPS数据
            gps_data = GPSData(
                timestamp=timestamp,
                latitude=latitude,
                longitude=longitude,
                altitude=altitude,
                quality=quality,
                satellite_count=satellite_count,
                hdop=hdop,
                rtk_status=self._determine_rtk_status(quality, parts)
            )
            
            self.last_gps_data = gps_data
            return gps_data
            
        except Exception as e:
            raise GNSSError(f"GGA解析失败: {str(e)}", gnss_type="gga")
    
    def _parse_rmc(self, sentence: str) -> Optional[GPSData]:
        """
        解析RMC语句 - 推荐最小定位数据
        
        Args:
            sentence: RMC语句
            
        Returns:
            GPS数据或None
        """
        try:
            parts = sentence.split(',')
            if len(parts) < 12:
                return None
            
            # 检查数据有效性
            if parts[2] != 'A':  # 数据不是有效的
                return None
            
            # 解析速度
            speed = self._parse_float(parts[7], 0.0)
            speed_ms = speed * 0.514444  # 节转m/s
            
            # 解析航向
            heading = self._parse_float(parts[8], 0.0)
            
            # 解析时间
            timestamp_str = parts[1]
            timestamp = self._parse_timestamp(timestamp_str)
            
            # 解析日期
            date_str = parts[9]
            timestamp = self._parse_datetime(timestamp_str, date_str)
            
            # 如果有之前的GGA数据，更新速度和航向
            if self.last_gps_data:
                self.last_gps_data.speed = speed_ms
                self.last_gps_data.heading = heading
                self.last_gps_data.timestamp = timestamp
                return self.last_gps_data
            
            # 否则创建基本的GPS数据
            return GPSData(
                timestamp=timestamp,
                latitude=0.0,  # RMC不包含位置信息
                longitude=0.0,
                speed=speed_ms,
                heading=heading,
                quality=GPSQuality.GPS_SPS,
                rtk_status=RTKStatus.NOT_INITIALIZED
            )
            
        except Exception as e:
            raise GNSSError(f"RMC解析失败: {str(e)}", gnss_type="rmc")
    
    def _parse_vtg(self, sentence: str) -> Optional[GPSData]:
        """
        解析VTG语句 - 地面速度信息
        
        Args:
            sentence: VTG语句
            
        Returns:
            GPS数据或None
        """
        try:
            parts = sentence.split(',')
            if len(parts) < 9:
                return None
            
            # 解析地面速度
            speed_knots = self._parse_float(parts[5], 0.0)
            speed_ms = speed_knots * 0.514444  # 节转m/s
            
            # 解析航向
            heading = self._parse_float(parts[1], 0.0)
            
            # 如果有之前的GPS数据，更新速度和航向
            if self.last_gps_data:
                self.last_gps_data.speed = speed_ms
                self.last_gps_data.heading = heading
                return self.last_gps_data
            
            return None
            
        except Exception as e:
            raise GNSSError(f"VTG解析失败: {str(e)}", gnss_type="vtg")
    
    def _parse_gsa(self, sentence: str) -> Optional[GPSData]:
        """
        解析GSA语句 - 卫星状态信息
        
        Args:
            sentence: GSA语句
            
        Returns:
            GPS数据或None(不返回具体数据，只用于更新状态)
        """
        try:
            parts = sentence.split(',')
            if len(parts) < 18:
                return None
            
            # 解析定位模式
            mode1 = parts[2] if len(parts) > 2 else 'A'
            
            # 解析PDOP
            pdop = self._parse_float(parts[17], 99.0)
            
            # 如果有之前的GPS数据，更新PDOP
            if self.last_gps_data:
                self.last_gps_data.pdop = pdop
                return self.last_gps_data
            
            return None
            
        except Exception as e:
            raise GNSSError(f"GSA解析失败: {str(e)}", gnss_type="gsa")
    
    def _parse_gsv(self, sentence: str) -> Optional[GPSData]:
        """
        解析GSV语句 - 卫星详细信息
        
        Args:
            sentence: GSV语句
            
        Returns:
            GPS数据或None(不返回具体数据)
        """
        # GSV语句主要用于卫星可视信息，不返回GPS数据
        return None
    
    def _parse_timestamp(self, timestamp_str: str) -> datetime:
        """
        解析时间戳
        
        Args:
            timestamp_str: 时间戳字符串(HHMMSS.SS)
            
        Returns:
            datetime对象
        """
        if not timestamp_str or len(timestamp_str) < 6:
            return datetime.now()
        
        try:
            # 解析时分秒
            hours = int(timestamp_str[:2])
            minutes = int(timestamp_str[2:4])
            seconds = int(timestamp_str[4:6])
            microseconds = 0
            
            # 解析小数部分
            if len(timestamp_str) > 7:
                decimal_part = timestamp_str[7:]
                microseconds = int(float('0.' + decimal_part) * 1000000)
            
            now = datetime.now()
            return now.replace(hour=hours, minute=minutes, second=seconds, 
                             microsecond=microseconds, tzinfo=None)
            
        except Exception:
            return datetime.now()
    
    def _parse_datetime(self, time_str: str, date_str: str) -> datetime:
        """
        解析日期时间
        
        Args:
            time_str: 时间字符串
            date_str: 日期字符串(DDMMYY)
            
        Returns:
            datetime对象
        """
        try:
            # 解析日期
            if len(date_str) == 6:
                day = int(date_str[:2])
                month = int(date_str[2:4])
                year = int(date_str[4:6]) + 2000  # 假设是21世纪
            else:
                return self._parse_timestamp(time_str)
            
            # 解析时间
            if len(time_str) >= 6:
                hours = int(time_str[:2])
                minutes = int(time_str[2:4])
                seconds = int(time_str[4:6])
                microseconds = 0
                
                if len(time_str) > 7:
                    decimal_part = time_str[7:]
                    microseconds = int(float('0.' + decimal_part) * 1000000)
                
                return datetime(year, month, day, hours, minutes, seconds, microseconds)
            else:
                return datetime(year, month, day)
                
        except Exception:
            return datetime.now()
    
    def _parse_latitude(self, lat_str: str, lat_dir: str) -> Optional[float]:
        """
        解析纬度
        
        Args:
            lat_str: 纬度字符串(DDMM.MMMMMM)
            lat_dir: 纬度方向(N/S)
            
        Returns:
            纬度(度)或None
        """
        if not lat_str or not lat_dir:
            return None
        
        try:
            degrees = int(float(lat_str) // 100)
            minutes = float(lat_str) - degrees * 100
            decimal_degrees = degrees + minutes / 60.0
            
            if lat_dir.upper() == 'S':
                decimal_degrees = -decimal_degrees
            
            return decimal_degrees
            
        except Exception:
            return None
    
    def _parse_longitude(self, lon_str: str, lon_dir: str) -> Optional[float]:
        """
        解析经度
        
        Args:
            lon_str: 经度字符串(DDDMM.MMMMMM)
            lon_dir: 经度方向(E/W)
            
        Returns:
            经度(度)或None
        """
        if not lon_str or not lon_dir:
            return None
        
        try:
            degrees = int(float(lon_str) // 100)
            minutes = float(lon_str) - degrees * 100
            decimal_degrees = degrees + minutes / 60.0
            
            if lon_dir.upper() == 'W':
                decimal_degrees = -decimal_degrees
            
            return decimal_degrees
            
        except Exception:
            return None
    
    def _parse_gps_quality(self, quality_str: str) -> GPSQuality:
        """
        解析GPS定位质量
        
        Args:
            quality_str: 质量字符串
            
        Returns:
            GPSQuality枚举
        """
        try:
            quality_code = int(quality_str) if quality_str else 0
            return GPSQuality(quality_code)
        except Exception:
            return GPSQuality.INVALID
    
    def _parse_int(self, value_str: str, default: int = 0) -> int:
        """
        解析整数
        
        Args:
            value_str: 数值字符串
            default: 默认值
            
        Returns:
            整数值
        """
        try:
            return int(float(value_str)) if value_str else default
        except Exception:
            return default
    
    def _parse_float(self, value_str: str, default: float = 0.0) -> float:
        """
        解析浮点数
        
        Args:
            value_str: 数值字符串
            default: 默认值
            
        Returns:
            浮点数值
        """
        try:
            return float(value_str) if value_str else default
        except Exception:
            return default
    
    def _determine_rtk_status(self, quality: GPSQuality, parts: list) -> RTKStatus:
        """
        根据GPS质量确定RTK状态
        
        Args:
            quality: GPS质量
            parts: NMEA语句分割结果
            
        Returns:
            RTKStatus枚举
        """
        if quality == GPSQuality.REAL_TIME_KINEMATIC:
            return RTKStatus.FIXED
        elif quality == GPSQuality.FLOAT_RTK:
            return RTKStatus.FLOATING
        elif quality == GPSQuality.GPS_SPS:
            return RTKStatus.NOT_INITIALIZED
        else:
            return RTKStatus.NOT_INITIALIZED
    
    def parse_gga(self, sentence: str) -> Optional[GPSData]:
        """
        解析GGA语句
        
        Args:
            sentence: GGA语句
            
        Returns:
            GPS数据或None
        """
        return self._parse_gga(sentence)
    
    def parse_rmc(self, sentence: str) -> Optional[GPSData]:
        """
        解析RMC语句
        
        Args:
            sentence: RMC语句
            
        Returns:
            GPS数据或None
        """
        return self._parse_rmc(sentence)
    
    def parse_vtg(self, sentence: str) -> Optional[GPSData]:
        """
        解析VTG语句
        
        Args:
            sentence: VTG语句
            
        Returns:
            GPS数据或None
        """
        return self._parse_vtg(sentence)
    
    def parse_line(self, line: str) -> Optional[GPSData]:
        """
        解析一行NMEA数据
        
        Args:
            line: NMEA语句
            
        Returns:
            GPS数据或None
        """
        return self.parse(line)
    
    def get_message_counts(self) -> Dict[str, int]:
        """
        获取消息统计
        
        Returns:
            消息计数字典
        """
        return self.message_counts.copy()
    
    def reset_counts(self) -> None:
        """重置消息计数"""
        for key in self.message_counts:
            self.message_counts[key] = 0
    
    def validate_checksum(self, sentence: str) -> bool:
        """
        验证NMEA校验和
        
        Args:
            sentence: NMEA语句
            
        Returns:
            True如果校验和正确，否则False
        """
        if '*' not in sentence:
            return False
        
        try:
            # 分离数据和校验和
            data_part, checksum_part = sentence.split('*', 1)
            
            # 计算校验和
            calculated_checksum = 0
            for char in data_part[1:]:  # 跳过$
                calculated_checksum ^= ord(char)
            
            # 转换为十六进制
            expected_checksum = calculated_checksum
            
            # 解析输入的校验和
            input_checksum = int(checksum_part, 16)
            
            return expected_checksum == input_checksum
            
        except Exception:
            return False


def create_parser() -> NMEAParser:
    """
    创建NMEA解析器实例
    
    Returns:
        NMEA解析器实例
    """
    return NMEAParser()