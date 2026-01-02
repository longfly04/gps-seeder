"""
时间工具模块
"""
import time
import datetime
from typing import Optional, Union, List, Tuple


def get_current_timestamp() -> datetime.datetime:
    """
    获取当前时间戳
    
    Returns:
        当前datetime对象
    """
    return datetime.datetime.now()


def get_current_timestamp_ms() -> int:
    """
    获取当前时间戳(毫秒)
    
    Returns:
        当前时间戳(毫秒)
    """
    return int(time.time() * 1000)


def get_current_timestamp_us() -> int:
    """
    获取当前时间戳(微秒)
    
    Returns:
        当前时间戳(微秒)
    """
    return int(time.time() * 1000000)


def format_timestamp(dt: datetime.datetime, format_str: str = "%Y-%m-%d %H:%M:%S") -> str:
    """
    格式化时间戳
    
    Args:
        dt: datetime对象
        format_str: 格式字符串
        
    Returns:
        格式化后的时间字符串
    """
    return dt.strftime(format_str)


def parse_timestamp(timestamp_str: str, format_str: str = "%Y-%m-%d %H:%M:%S") -> datetime.datetime:
    """
    解析时间戳字符串
    
    Args:
        timestamp_str: 时间戳字符串
        format_str: 格式字符串
        
    Returns:
        datetime对象
    """
    return datetime.datetime.strptime(timestamp_str, format_str)


def calculate_duration(start: datetime.datetime, end: datetime.datetime) -> float:
    """
    计算两个时间点之间的持续时间(秒)
    
    Args:
        start: 开始时间
        end: 结束时间
        
    Returns:
        持续时间(秒)
    """
    return (end - start).total_seconds()


def calculate_duration_ms(start: datetime.datetime, end: datetime.datetime) -> int:
    """
    计算两个时间点之间的持续时间(毫秒)
    
    Args:
        start: 开始时间
        end: 结束时间
        
    Returns:
        持续时间(毫秒)
    """
    return int((end - start).total_seconds() * 1000)


def calculate_duration_us(start: datetime.datetime, end: datetime.datetime) -> int:
    """
    计算两个时间点之间的持续时间(微秒)
    
    Args:
        start: 开始时间
        end: 结束时间
        
    Returns:
        持续时间(微秒)
    """
    return int((end - start).total_seconds() * 1000000)


def add_duration(dt: datetime.datetime, duration: float) -> datetime.datetime:
    """
    给时间添加持续时间
    
    Args:
        dt: 基准时间
        duration: 持续时间(秒)
        
    Returns:
        计算后的时间
    """
    return dt + datetime.timedelta(seconds=duration)


def add_duration_ms(dt: datetime.datetime, duration_ms: int) -> datetime.datetime:
    """
    给时间添加持续时间(毫秒)
    
    Args:
        dt: 基准时间
        duration_ms: 持续时间(毫秒)
        
    Returns:
        计算后的时间
    """
    return dt + datetime.timedelta(milliseconds=duration_ms)


def is_time_in_range(check_time: datetime.datetime, 
                    start_time: datetime.datetime, 
                    end_time: datetime.datetime) -> bool:
    """
    检查时间是否在指定范围内
    
    Args:
        check_time: 待检查时间
        start_time: 开始时间
        end_time: 结束时间
        
    Returns:
        True如果时间在范围内，否则False
    """
    return start_time <= check_time <= end_time


def get_time_difference(dt1: datetime.datetime, dt2: datetime.datetime) -> Tuple[int, int, int, int]:
    """
    计算两个时间点的差值
    
    Args:
        dt1: 第一个时间
        dt2: 第二个时间
        
    Returns:
        (天数, 小时数, 分钟数, 秒数)
    """
    diff = dt2 - dt1
    days = diff.days
    seconds = diff.seconds
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    seconds = seconds % 60
    
    return (days, hours, minutes, seconds)


def format_duration(duration_seconds: float) -> str:
    """
    格式化持续时间
    
    Args:
        duration_seconds: 持续时间(秒)
        
    Returns:
        格式化后的时间字符串
    """
    if duration_seconds < 1.0:
        return f"{duration_seconds*1000:.1f}ms"
    elif duration_seconds < 60.0:
        return f"{duration_seconds:.1f}s"
    elif duration_seconds < 3600.0:
        minutes = int(duration_seconds // 60)
        seconds = duration_seconds % 60
        return f"{minutes}m {seconds:.1f}s"
    else:
        hours = int(duration_seconds // 3600)
        minutes = int((duration_seconds % 3600) // 60)
        seconds = duration_seconds % 60
        return f"{hours}h {minutes}m {seconds:.1f}s"


def get_timezone_offset(dt: datetime.datetime) -> int:
    """
    获取时区偏移(分钟)
    
    Args:
        dt: datetime对象
        
    Returns:
        时区偏移(分钟)
    """
    offset = dt.utcoffset()
    return int(offset.total_seconds() // 60) if offset else 0


def convert_to_utc(dt: datetime.datetime) -> datetime.datetime:
    """
    转换时间到UTC
    
    Args:
        dt: 本地时间
        
    Returns:
        UTC时间
    """
    if dt.tzinfo is None:
        # 假设为本地时间
        local_offset = datetime.datetime.now() - datetime.datetime.utcnow()
        return dt - local_offset
    else:
        return dt.astimezone(datetime.timezone.utc)


def convert_from_utc(dt: datetime.datetime, timezone_offset: int = 0) -> datetime.datetime:
    """
    从UTC转换到本地时间
    
    Args:
        dt: UTC时间
        timezone_offset: 时区偏移(分钟)
        
    Returns:
        本地时间
    """
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=datetime.timezone.utc)
    
    local_offset = datetime.timedelta(minutes=timezone_offset)
    local_tz = datetime.timezone(local_offset)
    
    return dt.astimezone(local_tz)


def get_week_number(dt: datetime.datetime) -> int:
    """
    获取一年中的第几周
    
    Args:
        dt: datetime对象
        
    Returns:
        周数(1-53)
    """
    return dt.isocalendar()[1]


def get_day_of_year(dt: datetime.datetime) -> int:
    """
    获取一年中的第几天
    
    Args:
        dt: datetime对象
        
    Returns:
        天数(1-366)
    """
    return dt.timetuple().tm_yday


def is_weekend(dt: datetime.datetime) -> bool:
    """
    检查是否为周末
    
    Args:
        dt: datetime对象
        
    Returns:
        True如果为周末，否则False
    """
    return dt.weekday() >= 5


def is_business_day(dt: datetime.datetime) -> bool:
    """
    检查是否为工作日(周一到周五)
    
    Args:
        dt: datetime对象
        
    Returns:
        True如果为工作日，否则False
    """
    return dt.weekday() < 5


def get_next_business_day(dt: datetime.datetime) -> datetime.datetime:
    """
    获取下一个工作日
    
    Args:
        dt: 基准时间
        
    Returns:
        下一个工作日
    """
    result = dt
    while not is_business_day(result):
        result = result + datetime.timedelta(days=1)
    return result


def get_previous_business_day(dt: datetime.datetime) -> datetime.datetime:
    """
    获取上一个工作日
    
    Args:
        dt: 基准时间
        
    Returns:
        上一个工作日
    """
    result = dt
    while not is_business_day(result):
        result = result - datetime.timedelta(days=1)
    return result


def get_month_start(dt: datetime.datetime) -> datetime.datetime:
    """
    获取月份开始时间
    
    Args:
        dt: datetime对象
        
    Returns:
        月份开始时间
    """
    return dt.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def get_month_end(dt: datetime.datetime) -> datetime.datetime:
    """
    获取月份结束时间
    
    Args:
        dt: datetime对象
        
    Returns:
        月份结束时间
    """
    # 下个月的第一天减1秒
    if dt.month == 12:
        next_month = dt.replace(year=dt.year + 1, month=1, day=1)
    else:
        next_month = dt.replace(month=dt.month + 1, day=1)
    
    return next_month - datetime.timedelta(seconds=1)


def get_week_start(dt: datetime.datetime, week_start: int = 0) -> datetime.datetime:
    """
    获取周开始时间
    
    Args:
        dt: datetime对象
        week_start: 周开始日(0=周一, 6=周日)
        
    Returns:
        周开始时间
    """
    days_to_subtract = dt.weekday() - week_start
    if days_to_subtract < 0:
        days_to_subtract += 7
    
    week_start_dt = dt - datetime.timedelta(days=days_to_subtract)
    return week_start_dt.replace(hour=0, minute=0, second=0, microsecond=0)


def get_week_end(dt: datetime.datetime, week_start: int = 0) -> datetime.datetime:
    """
    获取周结束时间
    
    Args:
        dt: datetime对象
        week_start: 周开始日(0=周一, 6=周日)
        
    Returns:
        周结束时间
    """
    week_start_dt = get_week_start(dt, week_start)
    return week_start_dt + datetime.timedelta(days=6, hours=23, minutes=59, seconds=59, microseconds=999999)


def get_day_start(dt: datetime.datetime) -> datetime.datetime:
    """
    获取日期开始时间
    
    Args:
        dt: datetime对象
        
    Returns:
        日期开始时间(00:00:00)
    """
    return dt.replace(hour=0, minute=0, second=0, microsecond=0)


def get_day_end(dt: datetime.datetime) -> datetime.datetime:
    """
    获取日期结束时间
    
    Args:
        dt: datetime对象
        
    Returns:
        日期结束时间(23:59:59.999999)
    """
    return dt.replace(hour=23, minute=59, second=59, microsecond=999999)


def calculate_age(birth_date: datetime.datetime, reference_date: Optional[datetime.datetime] = None) -> int:
    """
    计算年龄
    
    Args:
        birth_date: 出生日期
        reference_date: 基准日期(默认为当前日期)
        
    Returns:
        年龄
    """
    if reference_date is None:
        reference_date = datetime.datetime.now()
    
    age = reference_date.year - birth_date.year
    
    if (reference_date.month, reference_date.day) < (birth_date.month, birth_date.day):
        age -= 1
    
    return age


def time_since_epoch(dt: datetime.datetime) -> float:
    """
    计算从Unix纪元以来的时间(秒)
    
    Args:
        dt: datetime对象
        
    Returns:
        Unix时间戳
    """
    return dt.timestamp()


def time_since_epoch_ms(dt: datetime.datetime) -> int:
    """
    计算从Unix纪元以来的时间(毫秒)
    
    Args:
        dt: datetime对象
        
    Returns:
        Unix时间戳(毫秒)
    """
    return int(dt.timestamp() * 1000)


def epoch_to_datetime(timestamp: float) -> datetime.datetime:
    """
    Unix时间戳转datetime
    
    Args:
        timestamp: Unix时间戳
        
    Returns:
        datetime对象
    """
    return datetime.datetime.fromtimestamp(timestamp)


def epoch_ms_to_datetime(timestamp_ms: int) -> datetime.datetime:
    """
    Unix时间戳(毫秒)转datetime
    
    Args:
        timestamp_ms: Unix时间戳(毫秒)
        
    Returns:
        datetime对象
    """
    return datetime.datetime.fromtimestamp(timestamp_ms / 1000)


def get_time_components(dt: datetime.datetime) -> Tuple[int, int, int, int, int, int, int]:
    """
    获取时间的各个组件
    
    Args:
        dt: datetime对象
        
    Returns:
        (年, 月, 日, 时, 分, 秒, 微秒)
    """
    return (dt.year, dt.month, dt.day, dt.hour, dt.minute, dt.second, dt.microsecond)


def set_time_components(dt: datetime.datetime, year: Optional[int] = None, month: Optional[int] = None,
                       day: Optional[int] = None, hour: Optional[int] = None, minute: Optional[int] = None,
                       second: Optional[int] = None, microsecond: Optional[int] = None) -> datetime.datetime:
    """
    设置时间的各个组件
    
    Args:
        dt: 基准时间
        year: 年
        month: 月
        day: 日
        hour: 时
        minute: 分
        second: 秒
        microsecond: 微秒
        
    Returns:
        新的datetime对象
    """
    return dt.replace(
        year=dt.year if year is None else year,
        month=dt.month if month is None else month,
        day=dt.day if day is None else day,
        hour=dt.hour if hour is None else hour,
        minute=dt.minute if minute is None else minute,
        second=dt.second if second is None else second,
        microsecond=dt.microsecond if microsecond is None else microsecond
    )


def is_same_day(dt1: datetime.datetime, dt2: datetime.datetime) -> bool:
    """
    检查两个时间是否是同一天
    
    Args:
        dt1: 第一个时间
        dt2: 第二个时间
        
    Returns:
        True如果是同一天，否则False
    """
    return dt1.date() == dt2.date()


def is_same_week(dt1: datetime.datetime, dt2: datetime.datetime, week_start: int = 0) -> bool:
    """
    检查两个时间是否是同一周
    
    Args:
        dt1: 第一个时间
        dt2: 第二个时间
        week_start: 周开始日(0=周一, 6=周日)
        
    Returns:
        True如果是同一周，否则False
    """
    week1_start = get_week_start(dt1, week_start)
    week2_start = get_week_start(dt2, week_start)
    return week1_start == week2_start


def is_same_month(dt1: datetime.datetime, dt2: datetime.datetime) -> bool:
    """
    检查两个时间是否是同一月
    
    Args:
        dt1: 第一个时间
        dt2: 第二个时间
        
    Returns:
        True如果是同一月，否则False
    """
    return dt1.year == dt2.year and dt1.month == dt2.month


def get_next_second(dt: datetime.datetime) -> datetime.datetime:
    """
    获取下一秒
    
    Args:
        dt: 基准时间
        
    Returns:
        下一秒
    """
    return dt + datetime.timedelta(seconds=1)


def get_previous_second(dt: datetime.datetime) -> datetime.datetime:
    """
    获取上一秒
    
    Args:
        dt: 基准时间
        
    Returns:
        上一秒
    """
    return dt - datetime.timedelta(seconds=1)


def get_next_minute(dt: datetime.datetime) -> datetime.datetime:
    """
    获取下一分钟
    
    Args:
        dt: 基准时间
        
    Returns:
        下一分钟
    """
    return dt + datetime.timedelta(minutes=1)


def get_previous_minute(dt: datetime.datetime) -> datetime.datetime:
    """
    获取上一分钟
    
    Args:
        dt: 基准时间
        
    Returns:
        上一分钟
    """
    return dt - datetime.timedelta(minutes=1)


def get_next_hour(dt: datetime.datetime) -> datetime.datetime:
    """
    获取下一小时
    
    Args:
        dt: 基准时间
        
    Returns:
        下一小时
    """
    return dt + datetime.timedelta(hours=1)


def get_previous_hour(dt: datetime.datetime) -> datetime.datetime:
    """
    获取上一小时
    
    Args:
        dt: 基准时间
        
    Returns:
        上一小时
    """
    return dt - datetime.timedelta(hours=1)


def get_next_day(dt: datetime.datetime) -> datetime.datetime:
    """
    获取下一天
    
    Args:
        dt: 基准时间
        
    Returns:
        下一天
    """
    return dt + datetime.timedelta(days=1)


def get_previous_day(dt: datetime.datetime) -> datetime.datetime:
    """
    获取上一天
    
    Args:
        dt: 基准时间
        
    Returns:
        上一天
    """
    return dt - datetime.timedelta(days=1)


def get_next_week(dt: datetime.datetime, week_start: int = 0) -> datetime.datetime:
    """
    获取下一周
    
    Args:
        dt: 基准时间
        week_start: 周开始日(0=周一, 6=周日)
        
    Returns:
        下一周开始时间
    """
    week_start_dt = get_week_start(dt, week_start)
    return week_start_dt + datetime.timedelta(days=7)


def get_previous_week(dt: datetime.datetime, week_start: int = 0) -> datetime.datetime:
    """
    获取上一周
    
    Args:
        dt: 基准时间
        week_start: 周开始日(0=周一, 6=周日)
        
    Returns:
        上一周开始时间
    """
    week_start_dt = get_week_start(dt, week_start)
    return week_start_dt - datetime.timedelta(days=7)


def get_next_month(dt: datetime.datetime) -> datetime.datetime:
    """
    获取下一个月
    
    Args:
        dt: 基准时间
        
    Returns:
        下一个月开始时间
    """
    if dt.month == 12:
        return dt.replace(year=dt.year + 1, month=1, day=1)
    else:
        return dt.replace(month=dt.month + 1, day=1)


def get_previous_month(dt: datetime.datetime) -> datetime.datetime:
    """
    获取上一个月
    
    Args:
        dt: 基准时间
        
    Returns:
        上一个月开始时间
    """
    if dt.month == 1:
        return dt.replace(year=dt.year - 1, month=12, day=1)
    else:
        return dt.replace(month=dt.month - 1, day=1)


def sleep(seconds: float) -> None:
    """
    休眠指定时间
    
    Args:
        seconds: 休眠时间(秒)
    """
    time.sleep(seconds)


def sleep_ms(milliseconds: int) -> None:
    """
    休眠指定时间(毫秒)
    
    Args:
        milliseconds: 休眠时间(毫秒)
    """
    time.sleep(milliseconds / 1000.0)


def get_time_since(start_time: datetime.datetime) -> float:
    """
    获取从指定时间到现在的时间间隔(秒)
    
    Args:
        start_time: 开始时间
        
    Returns:
        时间间隔(秒)
    """
    return calculate_duration(start_time, get_current_timestamp())


def get_time_since_ms(start_time: datetime.datetime) -> int:
    """
    获取从指定时间到现在的时间间隔(毫秒)
    
    Args:
        start_time: 开始时间
        
    Returns:
        时间间隔(毫秒)
    """
    return calculate_duration_ms(start_time, get_current_timestamp())