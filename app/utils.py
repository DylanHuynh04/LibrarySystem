"""
Module chứa các hàm tiện ích dùng chung cho toàn hệ thống:
- Chuẩn hóa chuỗi tiếng Việt không dấu (phục vụ tìm kiếm < 1 giây).
- Chuẩn hóa mã ISBN (bỏ dấu gạch ngang).
- Cộng số tháng theo lịch (xử lý ngày cuối tháng như 31/01 -> 28/02).
- Định dạng ngày/giờ kiểu Việt Nam (dd/mm/yyyy).
- Băm và kiểm tra mật khẩu bằng PBKDF2-HMAC-SHA256 (thư viện chuẩn Python).
"""
import calendar
import hashlib
import hmac
import os
import re
import unicodedata
from datetime import date, datetime


def normalize_text(text: str) -> str:
    """
    Chuẩn hóa văn bản tiếng Việt thành chữ thường không dấu, gom khoảng trắng.
    Ví dụ: 'Lập trình Python' -> 'lap trinh python'
    Dùng để lưu vào cột *_norm giúp tìm kiếm không phân biệt dấu và hoa/thường.
    """
    if not text:
        return ""
    # Chuyển chữ đ/Đ riêng vì unicodedata NFKD không tách chữ đ
    text = text.replace("đ", "d").replace("Đ", "D")
    nfkd = unicodedata.normalize("NFKD", text)
    ascii_text = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", ascii_text.lower()).strip()


def normalize_isbn(isbn: str) -> str:
    """
    Chuẩn hóa mã ISBN bằng cách loại bỏ dấu gạch ngang và khoảng trắng.
    Ví dụ: '978-604-1234-56-7' -> '9786041234567'
    """
    if not isbn:
        return ""
    return re.sub(r"[^0-9xX]", "", isbn).lower()


def add_months(start_date: date, months: int) -> date:
    """
    Cộng thêm số tháng theo lịch vào một ngày bất kỳ.
    Nếu ngày ban đầu vượt quá số ngày của tháng đích (vd: 31/01 + 1 tháng),
    tự động lấy ngày cuối cùng của tháng đích (28/02 hoặc 29/02).
    """
    month_index = start_date.month - 1 + months
    year = start_date.year + month_index // 12
    month = month_index % 12 + 1
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(start_date.day, last_day))


def format_date_vn(d: date | datetime | None) -> str:
    """Định dạng ngày theo chuẩn Việt Nam dd/mm/yyyy để hiển thị trên giao diện."""
    if d is None:
        return "-"
    return d.strftime("%d/%m/%Y")


def format_datetime_vn(dt: datetime | None) -> str:
    """Định dạng ngày giờ theo chuẩn dd/mm/yyyy HH:MM để hiển thị trên giao diện."""
    if dt is None:
        return "-"
    return dt.strftime("%d/%m/%Y %H:%M")


def hash_password(password: str, salt: str | None = None) -> str:
    """
    Băm mật khẩu bằng thuật toán PBKDF2-HMAC-SHA256 kèm salt ngẫu nhiên.
    Trả về chuỗi dạng '<salt>$<hash_hex>'.
    """
    if salt is None:
        salt = os.urandom(16).hex()
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000)
    return f"{salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Kiểm tra mật khẩu người dùng nhập có khớp với chuỗi băm đã lưu hay không."""
    if "$" not in stored_hash:
        return False
    salt, expected = stored_hash.split("$", 1)
    actual = hash_password(password, salt).split("$", 1)[1]
    return hmac.compare_digest(actual, expected)
