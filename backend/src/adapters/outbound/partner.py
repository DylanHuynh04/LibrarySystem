"""External Partner Library adapter (ĐH ABC) with Circuit Breaker protection."""
from typing import Any, Dict, List


class ABCPartnerAdapter:
    """Simulates HTTP sync with Partner University ĐH ABC + Circuit Breaker."""

    def __init__(self) -> None:
        self._forced_open: Dict[str, bool] = {}

    def set_circuit_open(self, partner_code: str, is_open: bool) -> None:
        self._forced_open[partner_code] = is_open

    def is_circuit_open(self, partner_code: str, partner_status: str = "ACTIVE") -> bool:
        return self._forced_open.get(partner_code, False) or partner_status != "ACTIVE"

    def can_borrow_from_partner(self, partner_code: str, partner_status: str) -> tuple[bool, str]:
        if self.is_circuit_open(partner_code, partner_status):
            return False, "CIRCUIT_OPEN"
        return True, "OK"

    def sync_licenses(self, partner_code: str, local_ebooks: List[Dict[str, Any]]) -> Dict[str, Any]:
        if self._forced_open.get(partner_code, False):
            return {
                "status": "CIRCUIT_OPEN",
                "message": "Không thể kết nối đối tác ĐH ABC (Circuit Breaker OPEN). Người đang mượn vẫn đọc bình thường.",
                "checked": len(local_ebooks),
                "discrepancies": [],
            }
        discrepancies = []
        for eb in local_ebooks:
            if eb.get("available_licenses", 0) > eb.get("total_licenses", 0):
                discrepancies.append({"ebook_id": eb["id"], "issue": "available_exceeds_total"})
        return {
            "status": "DISCREPANCY" if discrepancies else "OK",
            "message": f"Đã đồng bộ {len(local_ebooks)} đầu e-book từ đối tác {partner_code}.",
            "checked": len(local_ebooks),
            "discrepancies": discrepancies,
        }
