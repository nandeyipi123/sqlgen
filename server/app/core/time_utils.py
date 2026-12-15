"""时间工具：全系统统一使用 Asia/Shanghai 时区。

数据库里存的是不带时区的 "本地时间"，读出后直接格式化成字符串给前端，
前端不做任何时区转换（见 docs/04 §6 第 9 条）。
"""

from datetime import datetime, timezone, timedelta

# 中国只用一个时区，固定 +08:00，无需夏令时处理
CHINA_TZ = timezone(timedelta(hours=8))

# 前端/接口使用的时间格式
DT_FORMAT = "%Y-%m-%d %H:%M:%S"


def now_shanghai() -> datetime:
    """当前北京时间（不带时区信息，方便直接存 DATETIME 字段）。"""
    return datetime.now(CHINA_TZ).replace(tzinfo=None)


def format_dt(value: datetime | None) -> str | None:
    """把 datetime 格式化成接口契约要求的 yyyy-MM-dd HH:mm:ss。"""
    if value is None:
        return None
    return value.strftime(DT_FORMAT)


def today_start() -> datetime:
    """今天 00:00:00（北京时间），用于统计当日 token 用量。"""
    current = now_shanghai()
    return current.replace(hour=0, minute=0, second=0, microsecond=0)
