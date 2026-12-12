"""
Module định nghĩa ngoại lệ nghiệp vụ (BusinessError).
Dùng để trả về thông báo lỗi tiếng Việt rõ ràng kèm mã trạng thái HTTP phù hợp (400, 401, 403, 404, 409).
"""


class BusinessError(Exception):
    """Ngoại lệ được ném ra khi vi phạm quy tắc nghiệp vụ hoặc phân quyền."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
