"""Regression tests verifying COR-1 through COR-5 bug fixes in app/services/."""
from datetime import date, datetime

import pytest

from app.clock import set_mock_now
from app.models import Branch, Copy, Fine, Loan, Reservation, TransferRequest, User
from app.services.borrow_service import BorrowService
from app.services.catalog_service import CatalogService
from app.services.exceptions import BusinessError
from app.services.fine_calculator import FineCalculator
from app.services.ill_service import ILLService
from app.services.transfer_service import TransferService


def test_cor1_return_uses_return_branch_closed_weekday(db_session):
    """COR-1: Overdue calculation must use the return branch's closed_weekday, not the owning branch's."""
    # Make CN03 closed on Tuesday (weekday=1), while CN10 stays closed on Sunday (weekday=6)
    cn03 = db_session.query(Branch).filter(Branch.code == "CN03").first()
    cn03.closed_weekday = 1  # Tuesday
    db_session.commit()

    tt10 = db_session.query(User).filter(User.user_code == "TT10").first()
    tt03 = db_session.query(User).filter(User.user_code == "TT03").first()

    # Borrow CN10-0001 on 2026-06-01 (Monday) -> due 2026-07-01 (Wednesday)
    set_mock_now(datetime(2026, 6, 1, 9, 0))
    BorrowService.checkout(db_session, tt10, "SV01", "CN10-0001")

    # Return at CN03 on 2026-07-08 (Wednesday):
    # Open days in (Jul 1, Jul 8]: Jul 2(Thu), 3(Fri), 4(Sat), 5(Sun-open at CN03!), 6(Mon), 7(Tue-CLOSED at CN03), 8(Wed) -> 6 open days
    set_mock_now(datetime(2026, 7, 8, 9, 0))
    result = BorrowService.return_book(db_session, tt03, "CN10-0001")
    assert result["fine_result"]["late_days"] == 6


def test_cor2_keep_at_return_branch_checks_reservation_queue(db_session):
    """COR-2: keep_at_return_branch must assign to waiting reservation at return branch instead of blindly AVAILABLE."""
    tt10 = db_session.query(User).filter(User.user_code == "TT10").first()
    tt03 = db_session.query(User).filter(User.user_code == "TT03").first()
    sv02 = db_session.query(User).filter(User.user_code == "SV02").first()

    # Borrow CN10-0001 and return at CN03 -> IN_TRANSIT
    BorrowService.checkout(db_session, tt10, "SV01", "CN10-0001")
    ret = BorrowService.return_book(db_session, tt03, "CN10-0001")
    tr = ret["transfer_request"]
    assert tr is not None

    # Create a pending transfer reservation at CN03 for book 1
    res = Reservation(
        user_id=sv02.id,
        book_id=1,
        pickup_branch_code="CN03",
        status="PENDING_TRANSFER",
        created_at=datetime(2026, 3, 2, 10, 0),
    )
    db_session.add(res)
    db_session.commit()

    TransferService.keep_at_return_branch(db_session, tt03, tr.id)
    db_session.expire_all()
    copy = db_session.query(Copy).filter(Copy.barcode == "CN10-0001").first()
    res = db_session.query(Reservation).filter(Reservation.id == res.id).first()
    assert copy.branch_code == "CN03"
    assert copy.status == "HELD"
    assert res.status == "READY_FOR_PICKUP"


def test_cor3_mark_copy_lost_rejects_non_available(db_session):
    """COR-3: Cannot mark an ON_LOAN copy as LOST directly."""
    tt10 = db_session.query(User).filter(User.user_code == "TT10").first()
    BorrowService.checkout(db_session, tt10, "SV01", "CN10-0001")
    copy = db_session.query(Copy).filter(Copy.barcode == "CN10-0001").first()
    with pytest.raises(BusinessError) as exc_info:
        CatalogService.mark_copy_lost(db_session, copy.id, tt10, "test")
    assert exc_info.value.status_code == 409


def test_cor4_librarian_cannot_pay_other_branch_fine(db_session):
    """COR-4: TT03 cannot collect a fine created at CN10."""
    tt10 = db_session.query(User).filter(User.user_code == "TT10").first()
    tt03 = db_session.query(User).filter(User.user_code == "TT03").first()

    set_mock_now(datetime(2026, 3, 2, 9, 0))
    BorrowService.checkout(db_session, tt10, "SV01", "CN10-0001")
    set_mock_now(datetime(2026, 4, 10, 9, 0))
    ret = BorrowService.return_book(db_session, tt10, "CN10-0001")
    fine = ret["fine"]
    assert fine is not None

    with pytest.raises(BusinessError) as exc_info:
        FineCalculator.pay_fine(db_session, fine.id, tt03)
    assert exc_info.value.status_code == 403

    # TT03's branch-scoped unpaid fines list excludes CN10 fines
    cn03_fines = FineCalculator.get_unpaid_fines(db_session, branch_code="CN03")
    assert all(f.id != fine.id for f in cn03_fines)


def test_cor5_ill_rejects_unknown_branch(db_session):
    """COR-5: ILL create_request validates branch_code exists instead of hitting IntegrityError."""
    sv01 = db_session.query(User).filter(User.user_code == "SV01").first()
    with pytest.raises(BusinessError) as exc_info:
        ILLService.create_request(db_session, sv01, "ABC", "CN99", "Clean Code", "Robert Martin")
    assert exc_info.value.status_code == 404
