"""Automated Hexagonal Architecture & PoLP boundary tests (matches CODE_DEPENDENCY_GRAPH.md §4)."""
import pathlib
import re

BACKEND_SRC = pathlib.Path(__file__).resolve().parents[1] / "src"

FORBIDDEN_IN_DOMAIN = re.compile(
    r"^(?:from|import)\s+(fastapi|sqlalchemy|starlette|uvicorn|httpx|openai|azure|backend\.src\.adapters|backend\.src\.bootstrap)\b",
    re.MULTILINE,
)
FORBIDDEN_IN_PORTS = re.compile(
    r"^(?:from|import)\s+(fastapi|sqlalchemy|starlette|uvicorn|backend\.src\.adapters|backend\.src\.bootstrap)\b",
    re.MULTILINE,
)


def _scan_dir(folder: pathlib.Path, pattern: re.Pattern) -> list[tuple[str, str]]:
    violations = []
    for py_file in folder.rglob("*.py"):
        text = py_file.read_text(encoding="utf-8")
        for match in pattern.finditer(text):
            violations.append((str(py_file.relative_to(BACKEND_SRC)), match.group(0)))
    return violations


def test_domain_has_zero_framework_or_adapter_imports():
    violations = _scan_dir(BACKEND_SRC / "domain", FORBIDDEN_IN_DOMAIN)
    assert violations == [], f"Domain boundary violated: {violations}"


def test_ports_have_zero_framework_or_adapter_imports():
    violations = _scan_dir(BACKEND_SRC / "ports", FORBIDDEN_IN_PORTS)
    assert violations == [], f"Ports boundary violated: {violations}"


def test_assistant_use_case_uses_only_ai_readonly_repo():
    code = (BACKEND_SRC / "application" / "use_cases" / "assistant.py").read_text(encoding="utf-8")
    assert "ai_readonly_repo.fetch_public_context()" in code
    for forbidden in ("FineModel", "LoanModel", "AuditLogModel", "RefreshTokenModel", "ReservationModel"):
        assert forbidden not in code, f"PoLP violation: {forbidden} referenced in assistant use case"
