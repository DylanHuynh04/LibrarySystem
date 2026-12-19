"""Domain StrEnums eliminating magic strings across LibrarySystem v2.0."""
from enum import StrEnum


class Role(StrEnum):
    STUDENT = "STUDENT"
    LECTURER = "LECTURER"
    LIBRARIAN = "LIBRARIAN"
    INVENTORY = "INVENTORY"
    ACCOUNTANT = "ACCOUNTANT"
    ADMIN = "ADMIN"


class CopyStatus(StrEnum):
    AVAILABLE = "AVAILABLE"
    HELD = "HELD"
    ON_LOAN = "ON_LOAN"
    IN_TRANSIT = "IN_TRANSIT"
    LOST = "LOST"


class LoanStatus(StrEnum):
    ON_LOAN = "ON_LOAN"
    RETURNED = "RETURNED"


class HoldStatus(StrEnum):
    PENDING = "PENDING"
    PENDING_TRANSFER = "PENDING_TRANSFER"
    READY_FOR_PICKUP = "READY_FOR_PICKUP"
    FULFILLED = "FULFILLED"
    EXPIRED = "EXPIRED"
    CANCELLED = "CANCELLED"


class EbookLoanStatus(StrEnum):
    ACTIVE = "ACTIVE"
    RETURNED = "RETURNED"
    EXPIRED = "EXPIRED"


class EbookHoldStatus(StrEnum):
    WAITING = "WAITING"
    READY = "READY"
    FULFILLED = "FULFILLED"
    EXPIRED = "EXPIRED"
    CANCELLED = "CANCELLED"


class TransferReason(StrEnum):
    RESERVATION = "RESERVATION"
    CROSS_BRANCH_RETURN = "CROSS_BRANCH_RETURN"


class TransferStatus(StrEnum):
    IN_TRANSIT = "IN_TRANSIT"
    RECEIVED = "RECEIVED"
    KEPT_AT_RETURN_BRANCH = "KEPT_AT_RETURN_BRANCH"


class ILLStatus(StrEnum):
    SUBMITTED = "SUBMITTED"
    APPROVED = "APPROVED"
    IN_TRANSIT = "IN_TRANSIT"
    RECEIVED_AT_BRANCH = "RECEIVED_AT_BRANCH"
    LOANED = "LOANED"
    RETURNED = "RETURNED"
    SENT_BACK = "SENT_BACK"
    REJECTED = "REJECTED"


class PointType(StrEnum):
    REN_LUYEN = "REN_LUYEN"
    THI_DUA = "THI_DUA"


class PartnerStatus(StrEnum):
    ACTIVE = "ACTIVE"
    PAUSED = "PAUSED"


class NotificationChannel(StrEnum):
    IN_APP = "IN_APP"
    EMAIL = "EMAIL"
    SMS = "SMS"


class Language(StrEnum):
    VI = "vi"
    EN = "en"


ACTIVE_HOLD_STATUSES = (
    HoldStatus.PENDING,
    HoldStatus.PENDING_TRANSFER,
    HoldStatus.READY_FOR_PICKUP,
)
WAITING_HOLD_STATUSES = (HoldStatus.PENDING, HoldStatus.PENDING_TRANSFER)
ACTIVE_EBOOK_HOLD_STATUSES = (EbookHoldStatus.WAITING, EbookHoldStatus.READY)
STAFF_ROLES = (Role.LIBRARIAN, Role.INVENTORY, Role.ACCOUNTANT, Role.ADMIN)
READER_ROLES = (Role.STUDENT, Role.LECTURER)
