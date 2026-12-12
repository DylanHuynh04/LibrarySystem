"""
Service quản lý Chính sách hệ thống (PolicyService - Tầng Business Logic).
- Đọc toàn bộ tham số nghiệp vụ từ bảng Policy (KHÔNG hard-code trong code).
- Cho phép Admin cập nhật chính sách và công tắc ưu tiên Giảng viên (CR-2), có ghi AuditLog.
"""
from typing import Any, Dict
from sqlalchemy.orm import Session

from app.clock import get_now
from app.models import Policy
from app.services.audit_service import AuditService
from app.services.exceptions import BusinessError

# Giá trị mặc định theo Request #2 (chỉ dùng khi seed hoặc khi khóa chưa có trong CSDL)
DEFAULT_POLICIES: Dict[str, tuple[str, str]] = {
    "student_loan_months": ("1", "Thời hạn mượn của Sinh viên (tháng)"),
    "student_max_books": ("4", "Số sách tối đa Sinh viên được mượn cùng lúc"),
    "student_max_renewals": ("0", "Số lần gia hạn tối đa của Sinh viên"),
    "student_fine_per_day": ("2000", "Tiền phạt trễ hạn của Sinh viên (VND/ngày/cuốn)"),
    "student_fine_cap": ("200000", "Mức trần tiền phạt của Sinh viên (VND/cuốn)"),
    "student_deduct_points": ("5", "Số điểm rèn luyện bị trừ khi Sinh viên trả trễ"),
    "lecturer_loan_months": ("4", "Thời hạn mượn của Giảng viên (tháng / 1 học kỳ)"),
    "lecturer_max_books": ("20", "Số sách tối đa Giảng viên được mượn cùng lúc"),
    "lecturer_max_renewals": ("1", "Số lần gia hạn tối đa của Giảng viên"),
    "lecturer_fine_per_day": ("0", "Tiền phạt trễ hạn của Giảng viên (VND/ngày)"),
    "lecturer_fine_cap": ("0", "Mức trần tiền phạt của Giảng viên (VND)"),
    "lecturer_deduct_points": ("5", "Số điểm thi đua bị trừ khi Giảng viên trả trễ"),
    "hold_expiry_days": ("3", "Số ngày giữ sách khi sẵn sàng nhận"),
    "lecturer_priority_enabled": ("false", "CR-2: Bật/tắt ưu tiên Giảng viên trong hàng đợi giữ chỗ"),
}


class PolicyService:
    """Quản lý đọc và cập nhật chính sách động trong bảng Policy."""

    @staticmethod
    def get_all(db: Session) -> list[Policy]:
        """Lấy danh sách toàn bộ bản ghi chính sách để hiển thị trên trang cấu hình Admin."""
        return db.query(Policy).order_by(Policy.id).all()

    @staticmethod
    def get_config(db: Session) -> Dict[str, Any]:
        """
        Đọc toàn bộ chính sách từ CSDL và chuyển kiểu dữ liệu chuẩn (int / bool)
        để các service nghiệp vụ sử dụng.
        """
        rows = {p.key: p.value for p in db.query(Policy).all()}

        def _int(key: str) -> int:
            raw = rows.get(key, DEFAULT_POLICIES[key][0])
            return int(raw)

        def _bool(key: str) -> bool:
            raw = rows.get(key, DEFAULT_POLICIES[key][0]).strip().lower()
            return raw in ("true", "1", "yes", "on")

        return {
            "student_loan_months": _int("student_loan_months"),
            "student_max_books": _int("student_max_books"),
            "student_max_renewals": _int("student_max_renewals"),
            "student_fine_per_day": _int("student_fine_per_day"),
            "student_fine_cap": _int("student_fine_cap"),
            "student_deduct_points": _int("student_deduct_points"),
            "lecturer_loan_months": _int("lecturer_loan_months"),
            "lecturer_max_books": _int("lecturer_max_books"),
            "lecturer_max_renewals": _int("lecturer_max_renewals"),
            "lecturer_fine_per_day": _int("lecturer_fine_per_day"),
            "lecturer_fine_cap": _int("lecturer_fine_cap"),
            "lecturer_deduct_points": _int("lecturer_deduct_points"),
            "hold_expiry_days": _int("hold_expiry_days"),
            "lecturer_priority_enabled": _bool("lecturer_priority_enabled"),
        }

    @staticmethod
    def update_policy(db: Session, key: str, value: str, actor_code: str) -> Policy:
        """
        Cập nhật giá trị một khóa chính sách, kiểm tra hợp lệ và ghi AuditLog.
        """
        policy = db.query(Policy).filter(Policy.key == key).first()
        if not policy:
            raise BusinessError(f"Không tìm thấy khóa chính sách: {key}", 404)

        clean_val = value.strip()
        if key == "lecturer_priority_enabled":
            if clean_val.lower() not in ("true", "false", "1", "0"):
                raise BusinessError("Giá trị công tắc ưu tiên phải là true hoặc false")
            clean_val = "true" if clean_val.lower() in ("true", "1") else "false"
        else:
            if not clean_val.isdigit() or int(clean_val) < 0:
                raise BusinessError(f"Giá trị của '{key}' phải là số nguyên không âm")

        before = {"value": policy.value}
        policy.value = clean_val
        policy.updated_at = get_now()
        AuditService.log(
            db,
            actor_code=actor_code,
            action="UPDATE_POLICY",
            entity_type="Policy",
            entity_id=key,
            before_state=before,
            after_state={"value": clean_val},
        )
        db.commit()
        db.refresh(policy)
        return policy
