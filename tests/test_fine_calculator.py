"""
Kiểm thử module FineCalculator & xử lý vi phạm/tiền phạt.
Truy vết yêu cầu: F5 (Tính phạt & vi phạm), Request #2, DT3, RT-01..RT-13, FN-01..FN-07, COR-1, COR-4.
Nguồn: docs/Bốn cuốn sách(2).docx, docs/HANDOVER.md, docs/DESIGN.md.
"""
from datetime import date, datetime, timedelta

import pytest

from app.clock import set_mock_now
from app.models import AuditLog, Branch, User
from app.services.borrow_service import BorrowService
from app.services.exceptions import BusinessError
from app.services.fine_calculator import FineCalculator
from app.services.policy_service import PolicyService
from tests.conftest import login_as


def _default_cfg(db_session):
    """Đọc cấu hình chính sách mặc định từ bảng Policy trong CSDL test."""
    return PolicyService.get_config(db_session)


# --- Unit tests thuần cho FineCalculator.calculate (không phụ thuộc UI) ---


def test_student_returned_before_or_on_due_date_is_zero(db_session):
    """TC-FN-01 | Req: F5 (RT-01, RT-02, DT3-R1) | SV trả trước hạn hoặc đúng ngày hạn → 0đ, không vi phạm."""
    cfg = _default_cfg(db_session)
    due = date(2026, 6, 10)

    before = FineCalculator.calculate("STUDENT", due, date(2026, 6, 8), set(), cfg)
    on_due = FineCalculator.calculate("STUDENT", due, due, set(), cfg)

    assert before == {
        "late_days": 0,
        "fine_vnd": 0,
        "violation": False,
        "deducted_points": 0,
        "point_type": "REN_LUYEN",
    }
    assert on_due == {
        "late_days": 0,
        "fine_vnd": 0,
        "violation": False,
        "deducted_points": 0,
        "point_type": "REN_LUYEN",
    }


def test_student_late_1_open_day(db_session):
    """TC-FN-02 | Req: F5 (RT-03, DT3-R3a) | SV trễ 1 ngày mở cửa → 2.000đ + trừ 5 điểm REN_LUYEN."""
    cfg = _default_cfg(db_session)
    res = FineCalculator.calculate("STUDENT", date(2026, 6, 10), date(2026, 6, 11), set(), cfg)

    assert res["late_days"] == 1
    assert res["fine_vnd"] == 2000
    assert res["violation"] is True
    assert res["deducted_points"] == 5
    assert res["point_type"] == "REN_LUYEN"


def test_student_late_5_and_99_open_days(db_session):
    """TC-FN-03 | Req: F5 (RT-04, DT3-R3b, DT3-R3c) | SV trễ 5 ngày = 10.000đ; 99 ngày (biên dưới trần) = 198.000đ."""
    cfg = _default_cfg(db_session)
    due = date(2026, 1, 1)

    res_5 = FineCalculator.calculate("STUDENT", due, due + timedelta(days=5), set(), cfg)
    assert res_5["late_days"] == 5
    assert res_5["fine_vnd"] == 10000
    assert res_5["deducted_points"] == 5
    assert res_5["point_type"] == "REN_LUYEN"

    res_99 = FineCalculator.calculate("STUDENT", due, due + timedelta(days=99), set(), cfg)
    assert res_99["late_days"] == 99
    assert res_99["fine_vnd"] == 198000
    assert res_99["violation"] is True


@pytest.mark.parametrize("late_days", [100, 101, 365])
def test_student_fine_capped_at_200000(db_session, late_days):
    """TC-FN-04 | Req: F5 (RT-05, RT-06, DT3-R4a, DT3-R4b) | SV trễ 100/101/365 ngày → chạm trần 200.000đ."""
    cfg = _default_cfg(db_session)
    due = date(2026, 1, 1)
    res = FineCalculator.calculate("STUDENT", due, due + timedelta(days=late_days), set(), cfg)

    assert res["late_days"] == late_days
    assert res["fine_vnd"] == 200000
    assert res["violation"] is True
    assert res["deducted_points"] == 5
    assert res["point_type"] == "REN_LUYEN"


def test_lecturer_late_10_days_zero_vnd_deducts_thi_dua(db_session):
    """TC-FN-05 | Req: F5 (RT-07, DT3-R6) | GV trễ 10 ngày → 0đ + ghi vi phạm trừ 5 điểm THI_DUA."""
    cfg = _default_cfg(db_session)
    res = FineCalculator.calculate("LECTURER", date(2026, 6, 1), date(2026, 6, 11), set(), cfg)

    assert res["late_days"] == 10
    assert res["fine_vnd"] == 0
    assert res["violation"] is True
    assert res["deducted_points"] == 5
    assert res["point_type"] == "THI_DUA"


def test_lecturer_on_time_zero_and_no_violation(db_session):
    """TC-FN-06 | Req: F5 (DT3-R5) | GV trả đúng hạn → 0đ, không ghi vi phạm."""
    cfg = _default_cfg(db_session)
    res = FineCalculator.calculate("LECTURER", date(2026, 6, 1), date(2026, 6, 1), set(), cfg)

    assert res["late_days"] == 0
    assert res["fine_vnd"] == 0
    assert res["violation"] is False
    assert res["deducted_points"] == 0
    assert res["point_type"] == "THI_DUA"


def test_skip_thu_fri_holidays_wed_due_sat_return_is_1_late_day(db_session):
    """TC-FN-07 | Req: F5 (RT-13) | Hạn thứ Tư, thứ Năm & thứ Sáu nghỉ lễ, trả thứ Bảy → chỉ 1 ngày trễ (2.000đ)."""
    cfg = _default_cfg(db_session)
    # 2026-04-29 là thứ Tư; 30/4 thứ Năm & 1/5 thứ Sáu nghỉ lễ; 2026-05-02 là thứ Bảy
    due_wed = date(2026, 4, 29)
    return_sat = date(2026, 5, 2)
    holidays = {date(2026, 4, 30), date(2026, 5, 1)}

    assert due_wed.weekday() == 2  # Wednesday
    assert return_sat.weekday() == 5  # Saturday

    res = FineCalculator.calculate("STUDENT", due_wed, return_sat, holidays, cfg)
    assert res["late_days"] == 1
    assert res["fine_vnd"] == 2000
    assert res["deducted_points"] == 5
    assert res["point_type"] == "REN_LUYEN"


def test_all_days_after_due_are_closed_means_no_fine(db_session):
    """TC-FN-08 | Req: F5 (DT3-R2, RT-12) | Mọi ngày sau hạn đều là ngày nghỉ/lễ → 0 ngày trễ, 0đ."""
    cfg = _default_cfg(db_session)
    holidays = {date(2026, 4, 30), date(2026, 5, 1)}
    res = FineCalculator.calculate("STUDENT", date(2026, 4, 29), date(2026, 5, 1), holidays, cfg)

    assert res["late_days"] == 0
    assert res["fine_vnd"] == 0
    assert res["violation"] is False
    assert res["deducted_points"] == 0


def test_callable_closed_days_skips_sunday_and_holidays(db_session):
    """TC-FN-09 | Req: F5 (ARC-03) | Truyền hàm callable bỏ qua Chủ nhật + lễ 30/4, 1/5."""
    cfg = _default_cfg(db_session)
    holidays = {date(2026, 4, 30), date(2026, 5, 1)}
    # 2026-04-29 (T4) -> 2026-05-04 (T2):
    # 30/4 lễ, 1/5 lễ, 2/5 T7 (mở), 3/5 CN (đóng), 4/5 T2 (mở) => 2 ngày trễ
    res = FineCalculator.calculate(
        "STUDENT",
        date(2026, 4, 29),
        date(2026, 5, 4),
        lambda d: d.weekday() == 6 or d in holidays,
        cfg,
    )
    assert res["late_days"] == 2
    assert res["fine_vnd"] == 4000


def test_dynamic_policy_changes_fine_calculation(db_session):
    """TC-FN-10 | Req: F5 (ARC-02) | Đổi tham số trong bảng Policy không cần sửa code."""
    PolicyService.update_policy(db_session, "student_fine_per_day", "5000", "ADMIN")
    PolicyService.update_policy(db_session, "student_fine_cap", "50000", "ADMIN")
    cfg = _default_cfg(db_session)

    res = FineCalculator.calculate("STUDENT", date(2026, 6, 1), date(2026, 6, 15), set(), cfg)
    assert res["late_days"] == 14
    assert res["fine_vnd"] == 50000  # Bị chặn bởi trần mới 50.000đ


# --- Integration tests với BorrowService, COR-1, COR-4 & báo cáo CSV ---


def test_return_book_uses_return_branch_closed_weekday_cor1(db_session):
    """TC-FN-11 | Req: F4, F5 (COR-1) | Trả khác chi nhánh tính ngày nghỉ theo chi nhánh trả, không phải chi nhánh sở hữu."""
    cn03 = db_session.query(Branch).filter(Branch.code == "CN03").first()
    cn03.closed_weekday = 1  # Đổi CN03 sang đóng cửa thứ Ba, CN10 vẫn đóng Chủ nhật
    db_session.commit()

    tt10 = db_session.query(User).filter(User.user_code == "TT10").first()
    tt03 = db_session.query(User).filter(User.user_code == "TT03").first()

    # Mượn 01/06/2026 (T2) -> hạn trả 01/07/2026 (T4)
    set_mock_now(datetime(2026, 6, 1, 9, 0))
    BorrowService.checkout(db_session, tt10, "SV01", "CN10-0001")

    # Trả tại CN03 ngày 08/07/2026 (T4):
    # (01/07, 08/07]: 2(T5), 3(T6), 4(T7), 5(CN-CN03 mở), 6(T2), 7(T3-CN03 đóng), 8(T4) => 6 ngày mở cửa
    set_mock_now(datetime(2026, 7, 8, 9, 0))
    ret = BorrowService.return_book(db_session, tt03, "CN10-0001")
    assert ret["fine_result"]["late_days"] == 6
    assert ret["fine_result"]["fine_vnd"] == 12000
    assert ret["fine"].point_type == "REN_LUYEN"


def test_pay_fine_branch_scoping_and_audit_cor4(db_session):
    """TC-FN-12 | Req: F5 (FN-02, COR-4) | TT03 không thu được phạt của CN10; KT01 thu được, ghi AuditLog và chặn thu trùng."""
    tt10 = db_session.query(User).filter(User.user_code == "TT10").first()
    tt03 = db_session.query(User).filter(User.user_code == "TT03").first()
    kt01 = db_session.query(User).filter(User.user_code == "KT01").first()

    set_mock_now(datetime(2026, 3, 2, 9, 0))
    BorrowService.checkout(db_session, tt10, "SV01", "CN10-0001")
    set_mock_now(datetime(2026, 4, 10, 9, 0))
    ret = BorrowService.return_book(db_session, tt10, "CN10-0001")
    fine = ret["fine"]
    assert fine is not None

    # Danh sách phạt chưa thu của CN03 không chứa phạt của CN10
    cn03_unpaid = FineCalculator.get_unpaid_fines(db_session, branch_code="CN03")
    assert all(f.id != fine.id for f in cn03_unpaid)

    # TT03 bị chặn thu phạt CN10
    with pytest.raises(BusinessError) as exc:
        FineCalculator.pay_fine(db_session, fine.id, tt03)
    assert exc.value.status_code == 403

    # KT01 thu phạt thành công
    paid = FineCalculator.pay_fine(db_session, fine.id, kt01)
    assert paid.paid is True
    assert paid.paid_by == "KT01"
    assert db_session.query(AuditLog).filter(AuditLog.action == "PAY_FINE", AuditLog.entity_id == str(fine.id)).first() is not None

    # Chặn thu trùng lần 2
    with pytest.raises(BusinessError):
        FineCalculator.pay_fine(db_session, fine.id, kt01)


def test_accountant_export_fines_csv(client):
    """TC-FN-13 | Req: F5, F6 (FN-04, FN-07) | Kế toán xuất CSV báo cáo phạt/vi phạm UTF-8 BOM."""
    login_as(client, "KT01")
    resp = client.get("/reports/fines/export")
    assert resp.status_code == 200
    assert "text/csv" in resp.headers.get("content-type", "")
    assert "bao_cao_vi_pham.csv" in resp.headers.get("content-disposition", "")
    body = resp.content.decode("utf-8-sig")
    assert "SV04" in body
    assert "10000" in body
    assert "REN_LUYEN" in body
