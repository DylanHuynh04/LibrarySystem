"""
Kiểm thử tính phạt & ghi nhận vi phạm (F5 — FineCalculator).
Nguồn yêu cầu: docs/Bốn cuốn sách(2).docx, docs/DESIGN.md (F5), docs/HANDOVER.md.
Bao phủ: đúng hạn 0đ, SV 1 ngày/100 ngày/101 ngày/365 ngày (trần 200.000đ + trừ 5đ REN_LUYEN),
GV 10 ngày (0đ + trừ 5đ THI_DUA), bỏ qua ngày lễ và Chủ nhật, thu phạt & phân quyền (COR-4).
"""
from datetime import date, datetime
from urllib.parse import unquote_plus

import pytest

from app.clock import set_mock_now
from app.models import Fine, User
from app.services.exceptions import BusinessError
from app.services.fine_calculator import FineCalculator
from app.services.policy_service import PolicyService
from tests.conftest import login_as


def _default_cfg() -> dict:
    return {
        "student_fine_per_day": 2000,
        "student_fine_cap": 200000,
        "student_deduct_points": 5,
        "lecturer_deduct_points": 5,
    }


def test_tc_fn01_student_on_time_and_early_return_zero_fine():
    """TC_FN01 | F5 | Unit: SV trả đúng hạn hoặc trước hạn -> 0đ, 0 ngày trễ, không vi phạm."""
    cfg = _default_cfg()
    due = date(2026, 6, 10)

    on_time = FineCalculator.calculate("STUDENT", due, due, set(), cfg)
    assert on_time == {
        "late_days": 0,
        "fine_vnd": 0,
        "violation": False,
        "deducted_points": 0,
        "point_type": "REN_LUYEN",
    }

    early = FineCalculator.calculate("STUDENT", due, date(2026, 6, 8), set(), cfg)
    assert early["late_days"] == 0
    assert early["fine_vnd"] == 0
    assert early["violation"] is False


def test_tc_fn02_student_one_open_day_late():
    """TC_FN02 | F5 | Unit: SV trễ 1 ngày mở cửa -> 2.000đ + trừ 5 điểm REN_LUYEN."""
    cfg = _default_cfg()
    res = FineCalculator.calculate(
        "STUDENT",
        due_date=date(2026, 6, 10),
        return_date=date(2026, 6, 11),
        closed_days=set(),
        cfg=cfg,
    )
    assert res["late_days"] == 1
    assert res["fine_vnd"] == 2000
    assert res["violation"] is True
    assert res["deducted_points"] == 5
    assert res["point_type"] == "REN_LUYEN"


@pytest.mark.parametrize(
    "late_days,expected_fine",
    [
        (99, 198000),
        (100, 200000),
        (101, 200000),
        (365, 200000),
    ],
)
def test_tc_fn03_student_fine_cap_at_200k(late_days: int, expected_fine: int):
    """TC_FN03 | F5 | BVA: SV trễ 99/100/101/365 ngày mở cửa -> trần tối đa 200.000đ."""
    from datetime import timedelta

    cfg = _default_cfg()
    due = date(2026, 1, 1)
    ret = due + timedelta(days=late_days)

    res = FineCalculator.calculate("STUDENT", due, ret, set(), cfg)
    assert res["late_days"] == late_days
    assert res["fine_vnd"] == expected_fine
    assert res["violation"] is True
    assert res["deducted_points"] == 5
    assert res["point_type"] == "REN_LUYEN"


def test_tc_fn04_lecturer_ten_days_late_zero_vnd_merit_points():
    """TC_FN04 | F5 | Unit: GV trễ 10 ngày mở cửa -> 0đ + trừ 5 điểm THI_DUA."""
    cfg = _default_cfg()
    res = FineCalculator.calculate(
        "LECTURER",
        due_date=date(2026, 6, 1),
        return_date=date(2026, 6, 11),
        closed_days=set(),
        cfg=cfg,
    )
    assert res["late_days"] == 10
    assert res["fine_vnd"] == 0
    assert res["violation"] is True
    assert res["deducted_points"] == 5
    assert res["point_type"] == "THI_DUA"


def test_tc_fn05_due_wednesday_thu_fri_holidays_return_saturday_one_late_day():
    """TC_FN05 | F5 | BVA: Hạn thứ Tư, thứ Năm & thứ Sáu nghỉ lễ, trả thứ Bảy -> chỉ 1 ngày trễ (2.000đ)."""
    cfg = _default_cfg()
    wednesday = date(2026, 6, 10)  # weekday() == 2
    thursday_holiday = date(2026, 6, 11)
    friday_holiday = date(2026, 6, 12)
    saturday = date(2026, 6, 13)
    assert wednesday.weekday() == 2
    assert saturday.weekday() == 5

    res = FineCalculator.calculate(
        "STUDENT",
        due_date=wednesday,
        return_date=saturday,
        closed_days={thursday_holiday, friday_holiday},
        cfg=cfg,
    )
    assert res["late_days"] == 1
    assert res["fine_vnd"] == 2000
    assert res["violation"] is True
    assert res["deducted_points"] == 5


def test_tc_fn06_all_days_after_due_closed_returns_zero_fine():
    """TC_FN06 | F5 | BVA: Mọi ngày trong (due_date, return_date] đều đóng cửa -> 0 ngày trễ, không vi phạm."""
    cfg = _default_cfg()
    due = date(2026, 6, 10)
    ret = date(2026, 6, 12)
    res = FineCalculator.calculate(
        "STUDENT",
        due_date=due,
        return_date=ret,
        closed_days={date(2026, 6, 11), date(2026, 6, 12)},
        cfg=cfg,
    )
    assert res["late_days"] == 0
    assert res["fine_vnd"] == 0
    assert res["violation"] is False
    assert res["deducted_points"] == 0


def test_tc_fn07_sunday_skipped_via_callable_predicate():
    """TC_FN07 | F5 | Unit: Hỗ trợ hàm kiểm tra ngày nghỉ (bỏ qua Chủ nhật weekday==6)."""
    cfg = _default_cfg()
    saturday = date(2026, 6, 13)  # weekday() == 5
    monday = date(2026, 6, 15)    # Chủ nhật 14/06 được bỏ qua -> chỉ trễ thứ Hai
    res = FineCalculator.calculate(
        "STUDENT",
        due_date=saturday,
        return_date=monday,
        closed_days=lambda d: d.weekday() == 6,
        cfg=cfg,
    )
    assert res["late_days"] == 1
    assert res["fine_vnd"] == 2000


def test_tc_fn08_policy_config_used_without_hardcode(db_session):
    """TC_FN08 | F5 | Integration: Đọc tham số phạt động từ bảng Policy thay vì hard-code."""
    cfg = PolicyService.get_config(db_session)
    assert cfg["student_fine_per_day"] == 2000
    assert cfg["student_fine_cap"] == 200000
    assert cfg["student_deduct_points"] == 5
    assert cfg["lecturer_deduct_points"] == 5

    res = FineCalculator.calculate("STUDENT", date(2026, 6, 1), date(2026, 6, 4), set(), cfg)
    assert res["late_days"] == 3
    assert res["fine_vnd"] == 6000


def test_tc_fn09_pay_fine_lifecycle_and_branch_scope(db_session, client):
    """TC_FN09 | F5, COR-4 | Security/Integration: Thu phạt đúng chi nhánh, chặn lặp và chặn TT03 thu phạt CN10."""
    set_mock_now(datetime(2026, 6, 20, 9, 0))
    fine = db_session.query(Fine).filter(Fine.paid == False).first()
    assert fine is not None

    sv01 = db_session.query(User).filter(User.user_code == "SV01").first()
    tt03 = db_session.query(User).filter(User.user_code == "TT03").first()
    tt10 = db_session.query(User).filter(User.user_code == "TT10").first()

    # Sinh viên không có quyền thu phạt
    with pytest.raises(BusinessError) as exc_sv:
        FineCalculator.pay_fine(db_session, fine.id, sv01)
    assert exc_sv.value.status_code == 403

    # COR-4: TT03 (CN03) không được thu khoản phạt phát sinh tại CN10
    with pytest.raises(BusinessError) as exc_tt03:
        FineCalculator.pay_fine(db_session, fine.id, tt03)
    assert exc_tt03.value.status_code == 403

    # HTTP: TT03 không thấy khoản phạt CN10 trên /desk và bị từ chối khi POST /fines/{id}/pay
    login_as(client, "TT03")
    resp_pay_forbidden = client.post(f"/fines/{fine.id}/pay", follow_redirects=False)
    assert resp_pay_forbidden.status_code == 303
    assert "CN03" in unquote_plus(resp_pay_forbidden.headers["location"])
    db_session.refresh(fine)
    assert fine.paid is False

    # TT10 thu thành công; thu lần 2 bị chặn
    paid = FineCalculator.pay_fine(db_session, fine.id, tt10)
    assert paid.paid is True
    assert paid.paid_by == "TT10"

    with pytest.raises(BusinessError):
        FineCalculator.pay_fine(db_session, fine.id, tt10)
