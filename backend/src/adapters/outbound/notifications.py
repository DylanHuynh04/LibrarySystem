"""Notification adapters (In-App + Mock Email/SMS) with Outbox reliability pattern."""
import json
import logging
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from backend.src.adapters.outbound.clock import default_clock
from backend.src.adapters.outbound.persistence.models import (
    NotificationModel,
    NotificationOutboxModel,
    NotificationPreferenceModel,
)

logger = logging.getLogger("library_v2.notifications")


class MultiChannelNotificationAdapter:
    """Delivers notifications via In-App DB + Outbox (Mock Email/SMS for dev) safely."""

    @staticmethod
    def dispatch(
        db: Session,
        recipient_code: str,
        event_type: str,
        title_vi: str,
        title_en: str,
        body_vi: str,
        body_en: str,
        payload: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Never raises into circulation transactions (Outbox resilience)."""
        try:
            pref = (
                db.query(NotificationPreferenceModel)
                .filter(NotificationPreferenceModel.user_code == recipient_code)
                .first()
            )
            in_app = pref.in_app_enabled if pref else True
            email_on = pref.email_enabled if pref else True
            sms_on = pref.sms_enabled if pref else False
            now = default_clock.now()
            payload_str = json.dumps(payload or {}, ensure_ascii=False)

            if in_app:
                db.add(
                    NotificationModel(
                        user_code=recipient_code,
                        channel="IN_APP",
                        event_type=event_type,
                        title_vi=title_vi,
                        title_en=title_en,
                        body_vi=body_vi,
                        body_en=body_en,
                        payload_json=payload_str,
                        is_read=False,
                        created_at=now,
                    )
                )
            if email_on:
                db.add(
                    NotificationOutboxModel(
                        channel="EMAIL",
                        recipient_code=recipient_code,
                        title_vi=title_vi,
                        title_en=title_en,
                        body_vi=body_vi,
                        body_en=body_en,
                        status="SENT",
                        created_at=now,
                    )
                )
                logger.info("[MockEmail] -> %s | %s", recipient_code, title_vi)
            if sms_on:
                db.add(
                    NotificationOutboxModel(
                        channel="SMS",
                        recipient_code=recipient_code,
                        title_vi=title_vi,
                        title_en=title_en,
                        body_vi=body_vi,
                        body_en=body_en,
                        status="SENT",
                        created_at=now,
                    )
                )
                logger.info("[MockSMS] -> %s | %s", recipient_code, title_vi)
        except Exception as exc:
            logger.warning("Notification dispatch skipped due to error: %s", exc)
