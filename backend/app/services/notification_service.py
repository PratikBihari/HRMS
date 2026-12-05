import asyncio
import logging
from typing import Optional

from sqlalchemy.orm import Session

from app.core.events import broadcaster
from app.models import Notification, NotificationPreference

logger = logging.getLogger("ydm.notifications")


async def send_notification_async(
    db: Session,
    tenant_id: str,
    user_id: str,
    title: str,
    message: str,
    category: str = "SYSTEM",
    link: Optional[str] = None,
    channels: Optional[list[str]] = None,
) -> Notification:
    pref = db.query(NotificationPreference).filter(NotificationPreference.user_id == user_id).first()
    active_channels = channels or ["IN_APP"]
    if pref:
        if not pref.in_app_enabled and "IN_APP" in active_channels:
            active_channels = [c for c in active_channels if c != "IN_APP"]
        if pref.email_enabled and "EMAIL" not in active_channels:
            active_channels.append("EMAIL")

    primary = Notification(
        tenant_id=tenant_id,
        user_id=user_id,
        title=title,
        message=message,
        channel="IN_APP",
        category=category,
        link=link,
        delivery_status="DELIVERED",
    )
    db.add(primary)

    for ch in active_channels:
        if ch != "IN_APP":
            logger.info("[%s DISPATCH] tenant=%s user=%s title=%s", ch, tenant_id, user_id, title)
            db.add(
                Notification(
                    tenant_id=tenant_id,
                    user_id=user_id,
                    title=title,
                    message=message,
                    channel=ch,
                    category=category,
                    link=link,
                    delivery_status="SENT",
                )
            )
    db.flush()

    await broadcaster.publish(
        tenant_id,
        user_id,
        "notification",
        {
            "id": primary.id,
            "title": primary.title,
            "message": primary.message,
            "category": primary.category,
            "link": primary.link,
            "is_read": False,
        },
    )
    return primary


def send_notification_sync(
    db: Session,
    tenant_id: str,
    user_id: str,
    title: str,
    message: str,
    category: str = "SYSTEM",
    link: Optional[str] = None,
) -> Notification:
    notif = Notification(
        tenant_id=tenant_id,
        user_id=user_id,
        title=title,
        message=message,
        channel="IN_APP",
        category=category,
        link=link,
        delivery_status="DELIVERED",
    )
    db.add(notif)
    db.flush()
    try:
        loop = asyncio.get_running_loop()
        loop.create_task(
            broadcaster.publish(
                tenant_id,
                user_id,
                "notification",
                {"id": notif.id, "title": title, "message": message, "category": category, "link": link, "is_read": False},
            )
        )
    except RuntimeError:
        pass
    return notif
