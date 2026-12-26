"""Pydantic v1/v2 compatible request schemas for /api/v1/* endpoints."""
from typing import Optional
from pydantic import BaseModel


class LoginRequest(BaseModel):
    user_code: str
    password: str


class RegisterRequest(BaseModel):
    user_code: str
    full_name: str
    email: str
    password: str
    role: str = "STUDENT"
    phone: Optional[str] = None


class AdminCreateUserRequest(BaseModel):
    user_code: str
    full_name: str
    email: str
    password: str
    role: str
    branch_code: Optional[str] = None
    phone: Optional[str] = None


class ChangePasswordRequest(BaseModel):
    old_password: str
    new_password: str


class LanguageRequest(BaseModel):
    language: str


class ReserveRequest(BaseModel):
    pickup_branch_code: str


class CheckoutRequest(BaseModel):
    borrower_code: str
    barcode: str
    idempotency_key: Optional[str] = None


class ReturnRequest(BaseModel):
    barcode: str
    return_date: Optional[str] = None
    return_note: Optional[str] = None
    condition: str = "GOOD"


class CreateTransferRequest(BaseModel):
    reservation_id: int
    copy_id: int


class AddBookRequest(BaseModel):
    isbn: str
    title: str
    author: str
    branch_code: str
    barcode: str
    shelf_location: str = ""
    category: str = ""
    summary: str = ""
    publisher: str = ""
    publish_year: Optional[int] = None


class MarkLostRequest(BaseModel):
    note: str = ""


class ILLCreateRequest(BaseModel):
    partner_code: str = "ABC"
    branch_code: str
    book_title: str
    book_author: str
    isbn: str = ""


class ILLTransitionRequest(BaseModel):
    new_status: str
    reject_reason: str = ""


class AssistantQueryRequest(BaseModel):
    question: str


class PolicyUpdateRequest(BaseModel):
    key: str
    value: str


class HolidayAddRequest(BaseModel):
    branch_code: str
    holiday_date: str
    reason: str


class PartnerStatusRequest(BaseModel):
    new_status: str


class CircuitBreakerRequest(BaseModel):
    circuit_open: bool


class NotificationPrefRequest(BaseModel):
    in_app_enabled: bool = True
    email_enabled: bool = True
    sms_enabled: bool = False
    remind_due_days_before: int = 3


class QRVerifyRequest(BaseModel):
    token: str
