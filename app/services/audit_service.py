"""
Service ghi Nhật ký kiểm toán (AuditService - Tầng Business Logic).
Chịu trách nhiệm ghi nhận bất biến mọi thao tác quan trọng: mượn, trả, gia hạn,
đặt giữ chỗ, thanh toán phạt, điều chuyển sách, đổi chính sách và chuyển trạng thái ILL.
"""
import json
from typing import Any, Optional
from sqlalchemy.orm import Session

from app.clock import get_now
from app.models import AuditLog


class AuditService:
    """Dịch vụ ghi nhật ký kiểm toán bất biến vào bảng audit_logs."""

    @staticmethod
    def log(
        db: Session,
        actor_code: str,
        action: str,
        entity_type: str,
        entity_id: Any,
        before_state: Optional[dict] = None,
        after_state: Optional[dict] = None,
        note: Optional[str] = None,
    ) -> AuditLog:
        """
        Tạo một bản ghi nhật ký kiểm toán mới trong phiên làm việc hiện tại.
        Lưu ý: hàm này chỉ db.add(), việc commit() do giao dịch chính thực hiện để đảm bảo nguyên tử.
        """
        entry = AuditLog(
            actor_code=actor_code,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id),
            before_state=json.dumps(before_state, ensure_ascii=False, default=str) if before_state else None,
            after_state=json.dumps(after_state, ensure_ascii=False, default=str) if after_state else None,
            note=note,
            created_at=get_now(),
        )
        db.add(entry)
        return entry
