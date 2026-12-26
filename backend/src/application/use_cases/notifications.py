"""Notifications & Preferences use cases."""
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from backend.src.adapters.outbound.persistence.models import (
    NotificationModel,
    NotificationPreferenceModel,
    UserModel,
)


def get_notifications(db: Session, user: UserModel) -> Dict[str, Any]:
    rows = (
        db.query(NotificationModel)
        .filter(NotificationModel.user_code == user.user_code)
        .order_by(NotificationModel.created_at.desc())
        .limit(50)
        .all()
    )
    pref = db.query(NotificationPreferenceModel).filter(NotificationPreferenceModel.user_code == user.user_code).first()
    if not pref:
        pref = NotificationPreferenceModel(user_code=user.user_code, in_app_enabled=True, email_enabled=True, sms_enabled=False, remind_due_days_before=3)
        db.add(pref)
        db.commit()
    return {
        "unread_count": sum(1 for r in rows if not r.is_read),
        "items": [
            {
                "id": r.id,
                "channel": r.channel,
                "event_type": r.event_type,
                "title_vi": r.title_vi,
                "title_en": r.title_en,
                "body_vi": r.body_vi,
                "body_en": r.body_en,
                "is_read": r.is_read,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ],
        "preferences": {
            "in_app_enabled": pref.in_app_enabled,
            "email_enabled": pref.email_enabled,
            "sms_enabled": pref.sms_enabled,
            "remind_due_days_before": pref.remind_due_days_before,
        },
    }


def mark_notifications_read(db: Session, user: UserModel, notification_id: Optional[int] = None) -> Dict[str, Any]:
    q = db.query(NotificationModel).filter(NotificationModel.user_code == user.user_code, NotificationModel.is_read == False)
    if notification_id is not None:
        q = q.filter(NotificationModel.id == notification_id)
    count = q.update({"is_read": True}, synchronize_session=False)
    db.commit()
    return {"marked_read": count}


def update_notification_preferences(
    db: Session,
    user: UserModel,
    in_app_enabled: bool,
    email_enabled: bool,
    sms_enabled: bool,
    remind_due_days_before: int,
) -> Dict[str, Any]:
    pref = db.query(NotificationPreferenceModel).filter(NotificationPreferenceModel.user_code == user.user_code).first()
    if not pref:
        pref = NotificationPreferenceModel(user_code=user.user_code)
        db.add(pref)
    pref.in_app_enabled = in_app_enabled
    pref.email_enabled = email_enabled
    pref.sms_enabled = sms_enabled
    pref.remind_due_days_before = max(1, min(14, remind_due_days_before))
    db.commit()
    return {
        "in_app_enabled": pref.in_app_enabled,
        "email_enabled": pref.email_enabled,
        "sms_enabled": pref.sms_enabled,
        "remind_due_days_before": pref.remind_due_days_before,
    }

