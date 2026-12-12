"""
Module định nghĩa ngoại lệ nghiệp vụ (BusinessError).
Hỗ trợ mã lỗi HTTP và đường dẫn chuyển hướng tùy chọn (vd: chuyển về /login khi 401 trên trình duyệt).
"""
from typing import Optional


class BusinessError(Exception):
    """Ngoại lệ được ném ra khi vi phạm quy tắc nghiệp vụ, xác thực hoặc phân quyền."""

    def __init__(self, message: str, status_code: int = 400, redirect_url: Optional[str] = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.redirect_url = redirect_url
