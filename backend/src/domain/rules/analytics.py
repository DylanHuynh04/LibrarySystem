"""Pure Analytics & Demand Forecasting rules (WMA + seasonal index + recommendations)."""
from typing import Any, Dict, List


def weighted_moving_average_forecast(
    weekly_history: List[int],
    horizon_weeks: int = 8,
    seasonal_factors: List[float] | None = None,
) -> List[Dict[str, Any]]:
    """Forecast next N weeks using Weighted Moving Average + exam-season multipliers."""
    if not weekly_history:
        weekly_history = [4, 5, 6, 5]
    weights = [1, 2, 3, 4][-len(weekly_history):]
    recent = weekly_history[-len(weights):]
    base = sum(v * w for v, w in zip(recent, weights)) / max(sum(weights), 1)
    factors = seasonal_factors or [1.0, 1.05, 1.15, 1.3, 1.25, 1.1, 0.95, 1.0]
    forecasts: List[Dict[str, Any]] = []
    for i in range(horizon_weeks):
        factor = factors[i % len(factors)]
        predicted = round(max(1.0, base * factor), 1)
        forecasts.append(
            {
                "week": f"W+{i + 1}",
                "predicted_loans": predicted,
                "seasonal_index": factor,
                "confidence_low": round(max(0.0, predicted * 0.85), 1),
                "confidence_high": round(predicted * 1.15, 1),
            }
        )
    return forecasts


def build_prescriptive_recommendations(
    book_title: str,
    branch_availability: Dict[str, int],
    predicted_peak: float,
    ebook_available: int = 0,
) -> List[Dict[str, str]]:
    """Generate actionable transfer/acquisition suggestions based on predicted demand."""
    recs: List[Dict[str, str]] = []
    if not branch_availability:
        return recs
    low_branch = min(branch_availability, key=lambda b: branch_availability[b])
    high_branch = max(branch_availability, key=lambda b: branch_availability[b])
    deficit = int(round(predicted_peak - branch_availability[low_branch]))
    if deficit > 0 and branch_availability[high_branch] >= 2 and high_branch != low_branch:
        transfer_qty = min(deficit, max(1, branch_availability[high_branch] - 1))
        recs.append(
            {
                "type": "TRANSFER",
                "title_vi": f"Điều chuyển {transfer_qty} bản '{book_title}' từ {high_branch} → {low_branch}",
                "title_en": f"Transfer {transfer_qty} copy/copies of '{book_title}' from {high_branch} → {low_branch}",
                "reason_vi": f"Dự báo cao điểm {predicted_peak:.0f} lượt/tuần, {low_branch} đang thiếu {deficit} bản khả dụng.",
                "reason_en": f"Forecast peak is {predicted_peak:.0f} loans/week; {low_branch} is short by {deficit} available copy/copies.",
            }
        )
    if deficit > 1 and ebook_available < 2:
        recs.append(
            {
                "type": "EBOOK_LICENSE",
                "title_vi": f"Mở thêm {min(deficit + 2, 10)} license E-book cho '{book_title}'",
                "title_en": f"Add {min(deficit + 2, 10)} E-book licenses for '{book_title}'",
                "reason_vi": "Giảm tải cho sách giấy trong mùa thi và đáp ứng đọc 24/7.",
                "reason_en": "Relieves print copy pressure during exam season and enables 24/7 access.",
            }
        )
    return recs
