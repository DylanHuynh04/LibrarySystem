"""Pure Python domain value objects and policy snapshots."""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional


@dataclass(frozen=True)
class PolicyConfig:
    """Snapshot of dynamic policies loaded from the policies table."""
    student_loan_months: int = 1
    student_max_books: int = 4
    student_max_renewals: int = 0
    student_fine_per_day: int = 2000
    student_fine_cap: int = 200000
    student_deduct_points: int = 5
    lecturer_loan_months: int = 4
    lecturer_max_books: int = 20
    lecturer_max_renewals: int = 1
    lecturer_fine_per_day: int = 0
    lecturer_fine_cap: int = 0
    lecturer_deduct_points: int = 5
    hold_expiry_days: int = 3
    lecturer_priority_enabled: bool = False
    # Lab 2 E-book policies
    ebook_student_loan_days: int = 7
    ebook_student_max_loans: int = 3
    ebook_student_max_renewals: int = 1
    ebook_lecturer_loan_days: int = 14
    ebook_lecturer_max_loans: int = 10
    ebook_lecturer_max_renewals: int = 2
    ebook_hold_hours: int = 24


@dataclass(frozen=True)
class FineCalculation:
    late_days: int
    fine_vnd: int
    violation: bool
    deducted_points: int
    point_type: str


@dataclass(frozen=True)
class CitationBundle:
    apa: str
    ieee: str
    bibtex: str


@dataclass(frozen=True)
class AssistantCitation:
    source_id: str
    title: str
    snippet: str


@dataclass(frozen=True)
class AssistantActionLink:
    label_vi: str
    label_en: str
    path: str


@dataclass(frozen=True)
class AssistantReply:
    answer: str
    citations: List[AssistantCitation] = field(default_factory=list)
    suggested_actions: List[AssistantActionLink] = field(default_factory=list)
    refused: bool = False
    model_used: str = "polp-local-rag"
    latency_ms: int = 0
    tokens_estimated: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)
