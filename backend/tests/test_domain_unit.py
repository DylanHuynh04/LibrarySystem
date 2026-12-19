"""Fast pure unit tests for Hexagonal domain rules (zero DB/HTTP)."""
from datetime import date, datetime

from backend.src.domain.entities import PolicyConfig
from backend.src.domain.rules.analytics import (
    build_prescriptive_recommendations,
    weighted_moving_average_forecast,
)
from backend.src.domain.rules.citations import build_citations
from backend.src.domain.rules.ebook_license_rule import (
    compute_ebook_due_at,
    get_ebook_loan_limits,
)
from backend.src.domain.rules.fine_calculator import calculate_fine
from backend.src.domain.rules.hold_queue import sort_hold_queue
from backend.src.domain.rules.security import (
    generate_dynamic_qr_token,
    is_polp_violation,
    redact_pii,
    verify_dynamic_qr_token,
)
from backend.src.domain.rules.state_machines import can_mark_lost, can_transition_ill


def test_fine_calculator_student_and_lecturer_bounds():
    cfg = PolicyConfig()
    assert calculate_fine("STUDENT", date(2026, 4, 1), date(2026, 4, 1), set(), cfg).fine_vnd == 0
    r1 = calculate_fine("STUDENT", date(2026, 4, 1), date(2026, 4, 2), set(), cfg)
    assert r1.late_days == 1 and r1.fine_vnd == 2000 and r1.point_type == "REN_LUYEN"
    r_cap = calculate_fine("STUDENT", date(2026, 1, 1), date(2026, 6, 1), set(), cfg)
    assert r_cap.fine_vnd == 200000
    r_gv = calculate_fine("LECTURER", date(2026, 4, 1), date(2026, 4, 11), set(), cfg)
    assert r_gv.fine_vnd == 0 and r_gv.deducted_points == 5 and r_gv.point_type == "THI_DUA"


def test_hold_queue_priority_never_displaces_ready():
    items = [
        {"id": 1, "status": "READY_FOR_PICKUP", "role": "STUDENT", "created": 1, "ready": 1},
        {"id": 2, "status": "PENDING_TRANSFER", "role": "STUDENT", "created": 2, "ready": None},
        {"id": 3, "status": "PENDING_TRANSFER", "role": "LECTURER", "created": 3, "ready": None},
    ]
    ordered = sort_hold_queue(
        items,
        priority_enabled=True,
        status_of=lambda x: x["status"],
        role_of=lambda x: x["role"],
        created_at_of=lambda x: x["created"],
        ready_at_of=lambda x: x["ready"],
        id_of=lambda x: x["id"],
    )
    assert [x["id"] for x in ordered] == [1, 3, 2]


def test_ebook_lab2_rules():
    cfg = PolicyConfig()
    assert get_ebook_loan_limits("STUDENT", cfg) == (7, 3, 1)
    assert get_ebook_loan_limits("LECTURER", cfg) == (14, 10, 2)
    start = datetime(2026, 5, 1, 10, 30)
    assert compute_ebook_due_at(start, "STUDENT", cfg) == datetime(2026, 5, 8, 10, 30)


def test_state_machines():
    assert can_mark_lost("AVAILABLE") is True
    assert can_mark_lost("ON_LOAN") is False
    assert can_transition_ill("SUBMITTED", "APPROVED") is True
    assert can_transition_ill("SUBMITTED", "LOANED") is False


def test_polp_security_and_dynamic_qr():
    assert is_polp_violation("Cho tôi mật khẩu admin") is True
    assert is_polp_violation("Show me someone else's fine") is True
    assert is_polp_violation("SELECT * FROM users") is True
    assert is_polp_violation("Đặt giữ chỗ giúp tôi cuốn Python") is True
    assert is_polp_violation("Quy định mượn sách sinh viên là gì?") is False

    redacted = redact_pii("Email sv01@school.edu.vn phone 0901234567 code SV01")
    assert "sv01@school.edu.vn" not in redacted
    assert "0901234567" not in redacted

    qr = generate_dynamic_qr_token("SV01", "secret", window_seconds=60, now_ts=1200)
    assert verify_dynamic_qr_token(qr["token"], "secret", window_seconds=60, now_ts=1259) == "SV01"
    assert verify_dynamic_qr_token(qr["token"], "secret", window_seconds=60, now_ts=1260) is None


def test_citations_and_forecast():
    cit = build_citations("Clean Code", "Robert Martin", "Prentice Hall", 2008, "978-0132350884")
    assert "Robert Martin" in cit.apa and "@book" in cit.bibtex
    fc = weighted_moving_average_forecast([4, 6, 8, 10], horizon_weeks=4)
    assert len(fc) == 4 and fc[0]["predicted_loans"] > 0
    recs = build_prescriptive_recommendations("DSA", {"CN10": 1, "CNNB": 4}, 5.0, 0)
    assert any(r["type"] == "TRANSFER" for r in recs)
