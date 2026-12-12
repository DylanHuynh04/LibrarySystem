"""
Service Lịch làm việc theo chi nhánh (CalendarService - Tầng Business Logic).
- Quản lý ngày nghỉ / ngày lễ cấu hình riêng cho từng chi nhánh (CN10, CN03, CNNB).
- Dời hạn trả sang ngày mở cửa kế tiếp nếu hạn trả rơi vào ngày đóng cửa.
- Đếm số ngày MỞ CỬA trong khoảng (hạn trả, ngày trả] để tính phạt chính xác.
"""
from datetime import date, timedelta
from typing import List, Set
from sqlalchemy.orm import Session

from app.models import Branch, Holiday
from app.services.audit_service import AuditService
from app.services.exceptions import BusinessError


class CalendarService:
    """Quản lý lịch nghỉ/lễ theo chi nhánh và tính toán ngày mở cửa."""

    @staticmethod
    def list_holidays(db: Session) -> List[Holiday]:
        """Lấy toàn bộ danh sách ngày nghỉ/lễ của các chi nhánh."""
        return db.query(Holiday).order_by(Holiday.holiday_date.asc()).all()

    @staticmethod
    def get_closed_dates(db: Session, branch_code: str) -> Set[date]:
        """Lấy tập hợp các ngày lễ/nghỉ đã cấu hình cho một chi nhánh."""
        rows = db.query(Holiday.holiday_date).filter(Holiday.branch_code == branch_code).all()
        return {r[0] for r in rows}

    @staticmethod
    def is_closed_day(
        db: Session,
        branch_code: str,
        target_date: date,
        holiday_dates: Set[date] | None = None,
        closed_weekday: int | None = None,
    ) -> bool:
        """
        Kiểm tra target_date có phải ngày đóng cửa của chi nhánh không
        (trùng ngày lễ trong bảng Holiday hoặc trùng thứ đóng cửa hàng tuần của chi nhánh).
        """
        if holiday_dates is None:
            holiday_dates = CalendarService.get_closed_dates(db, branch_code)
        if target_date in holiday_dates:
            return True

        if closed_weekday is None:
            branch = db.query(Branch).filter(Branch.code == branch_code).first()
            closed_weekday = branch.closed_weekday if branch else None

        if closed_weekday is not None and target_date.weekday() == closed_weekday:
            return True
        return False

    @staticmethod
    def next_open_day(db: Session, branch_code: str, target_date: date) -> tuple[date, bool]:
        """
        Nếu target_date rơi vào ngày đóng cửa, tự động dời sang ngày mở cửa kế tiếp.
        Trả về tuple (ngày_đã_điều_chỉnh, có_bị_dời_hay_không).
        """
        holiday_dates = CalendarService.get_closed_dates(db, branch_code)
        branch = db.query(Branch).filter(Branch.code == branch_code).first()
        closed_weekday = branch.closed_weekday if branch else None

        current = target_date
        shifted = False
        # Giới hạn vòng lặp tối đa 366 ngày để tránh treo nếu cấu hình sai
        for _ in range(366):
            if not CalendarService.is_closed_day(db, branch_code, current, holiday_dates, closed_weekday):
                return current, shifted
            current += timedelta(days=1)
            shifted = True
        return current, shifted

    @staticmethod
    def count_open_days_between(
        db: Session,
        branch_code: str,
        due_date: date,
        return_date: date,
    ) -> int:
        """
        Đếm số ngày MỞ CỬA trong khoảng nửa mở (due_date, return_date].
        Các ngày đóng cửa và ngày lễ của chi nhánh được bỏ qua, không tính vào ngày trễ.
        """
        if return_date <= due_date:
            return 0

        holiday_dates = CalendarService.get_closed_dates(db, branch_code)
        branch = db.query(Branch).filter(Branch.code == branch_code).first()
        closed_weekday = branch.closed_weekday if branch else None

        open_days = 0
        current = due_date + timedelta(days=1)
        while current <= return_date:
            if not CalendarService.is_closed_day(db, branch_code, current, holiday_dates, closed_weekday):
                open_days += 1
            current += timedelta(days=1)
        return open_days

    @staticmethod
    def add_holiday(db: Session, branch_code: str, holiday_date: date, reason: str, actor_code: str) -> Holiday:
        """Thêm một ngày nghỉ/lễ mới cho chi nhánh cụ thể và ghi AuditLog."""
        branch = db.query(Branch).filter(Branch.code == branch_code).first()
        if not branch:
            raise BusinessError(f"Chi nhánh {branch_code} không tồn tại", 404)

        existing = (
            db.query(Holiday)
            .filter(Holiday.branch_code == branch_code, Holiday.holiday_date == holiday_date)
            .first()
        )
        if existing:
            raise BusinessError("Ngày nghỉ này đã được cấu hình cho chi nhánh")

        holiday = Holiday(branch_code=branch_code, holiday_date=holiday_date, reason=reason.strip())
        db.add(holiday)
        AuditService.log(
            db,
            actor_code=actor_code,
            action="ADD_HOLIDAY",
            entity_type="Holiday",
            entity_id=f"{branch_code}:{holiday_date.isoformat()}",
            after_state={"branch_code": branch_code, "date": holiday_date.isoformat(), "reason": reason},
        )
        db.commit()
        db.refresh(holiday)
        return holiday

    @staticmethod
    def delete_holiday(db: Session, holiday_id: int, actor_code: str) -> None:
        """Xóa một ngày nghỉ khỏi cấu hình chi nhánh và ghi AuditLog."""
        holiday = db.query(Holiday).filter(Holiday.id == holiday_id).first()
        if not holiday:
            raise BusinessError("Không tìm thấy ngày nghỉ", 404)
        before = {"branch_code": holiday.branch_code, "date": holiday.holiday_date.isoformat()}
        db.delete(holiday)
        AuditService.log(
            db,
            actor_code=actor_code,
            action="DELETE_HOLIDAY",
            entity_type="Holiday",
            entity_id=str(holiday_id),
            before_state=before,
        )
        db.commit()
