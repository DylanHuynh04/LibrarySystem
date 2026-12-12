"""
Module đồng hồ hệ thống (Clock) theo múi giờ Việt Nam (Asia/Ho_Chi_Minh, UTC+7).
- Mọi thao tác lấy ngày/giờ hiện tại trong hệ thống đều đi qua module này.
- Hỗ trợ giả lập thời gian (set_mock_now) để kiểm thử hết hạn giữ chỗ 3 ngày và tính phạt trễ hạn mà không cần chờ thật.
"""
from datetime import date, datetime, timedelta, timezone
from typing import Optional

# Múi giờ cố định UTC+7 cho Việt Nam (tránh phụ thuộc gói tzdata trên Windows)
VN_TZ = timezone(timedelta(hours=7))

# Biến toàn cục lưu thời gian giả lập khi test (None = dùng giờ hệ thống thật)
_mock_now: Optional[datetime] = None


def get_now() -> datetime:
    """
    Trả về thời điểm hiện tại (datetime) theo múi giờ Asia/Ho_Chi_Minh.
    Nếu đang bật giả lập thời gian thì trả về thời điểm giả lập.
    """
    if _mock_now is not None:
        return _mock_now
    return datetime.now(VN_TZ)


def get_today() -> date:
    """
    Trả về ngày hiện tại (date) theo múi giờ Asia/Ho_Chi_Minh.
    Đảm bảo không bị lệch 1 ngày so với server UTC.
    """
    return get_now().date()


def set_mock_now(dt: Optional[datetime]) -> None:
    """
    Đặt thời gian giả lập cho mục đích kiểm thử.
    - Nếu truyền datetime chưa có múi giờ (naive), tự động gắn múi giờ UTC+7.
    - Nếu truyền None, khôi phục về giờ thật.
    """
    global _mock_now
    if dt is None:
        _mock_now = None
    elif dt.tzinfo is None:
        _mock_now = dt.replace(tzinfo=VN_TZ)
    else:
        _mock_now = dt.astimezone(VN_TZ)


def reset_clock() -> None:
    """Khôi phục đồng hồ về thời gian thực của hệ thống."""
    global _mock_now
    _mock_now = None
