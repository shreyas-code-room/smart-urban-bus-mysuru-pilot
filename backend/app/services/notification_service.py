"""
Delay Detection, Notification Deduplication, Cooldown & Firebase Cloud Messaging (FCM) Pipeline.
Operates with local fallback notification logging when Firebase service credentials are not configured.
"""
from __future__ import annotations

import logging
import os
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.domain import (
    Bus,
    DeviceToken,
    Notification,
    Route,
    UserSubscription,
)

logger = logging.getLogger(__name__)

_firebase_initialized = False


def _ensure_firebase() -> bool:
    global _firebase_initialized
    if _firebase_initialized:
        return True
    settings = get_settings()
    creds_path = settings.FIREBASE_CREDENTIALS_PATH.strip()
    if not creds_path or not os.path.exists(creds_path):
        return False
    try:
        import firebase_admin
        from firebase_admin import credentials

        if not firebase_admin._apps:
            cred = credentials.Certificate(creds_path)
            firebase_admin.initialize_app(cred)
        _firebase_initialized = True
        return True
    except Exception as exc:
        logger.warning("Firebase Admin initialization failed, using local fallback: %s", exc)
        return False


def send_fcm_push(tokens: list[str], title: str, body: str, data: dict[str, str]) -> str:
    if not tokens:
        return "LOGGED_NO_DEVICE_TOKENS"
    if not _ensure_firebase():
        return "SENT_LOCAL_FALLBACK"
    try:
        from firebase_admin import messaging

        msg = messaging.MulticastMessage(
            notification=messaging.Notification(title=title, body=body),
            data=data,
            tokens=tokens,
        )
        response = messaging.send_each_for_multicast(msg)
        if response.success_count > 0:
            return "DELIVERED_FCM"
        return "FAILED_FCM"
    except Exception as exc:
        logger.error("FCM multicast error: %s", exc)
        return "FAILED_FCM_FALLBACK"


def _is_within_cooldown(
    db: Session,
    event_id: str,
    user_id: Optional[str],
    notification_type: str,
    cooldown_seconds: int,
) -> bool:
    cutoff = datetime.now(timezone.utc) - timedelta(seconds=cooldown_seconds)
    stmt = select(Notification).where(
        Notification.event_id == event_id,
        Notification.notification_type == notification_type,
        Notification.sent_at >= cutoff,
    )
    if user_id:
        stmt = stmt.where(Notification.user_id == user_id)
    else:
        stmt = stmt.where(Notification.user_id.is_(None))
    existing = db.scalars(stmt).first()
    return existing is not None


def dispatch_targeted_notifications(
    db: Session,
    *,
    bus: Optional[Bus],
    route: Optional[Route],
    stop_id: Optional[str],
    event_id: str,
    notification_type: str,
    title: str,
    message: str,
    is_simulation: bool = True,
) -> list[Notification]:
    settings = get_settings()
    cooldown = settings.NOTIFICATION_COOLDOWN

    # Find matching subscriptions (targeted to bus, route, or stop)
    subs_stmt = select(UserSubscription)
    all_subs = db.scalars(subs_stmt).all()
    matching_user_ids: set[str] = set()
    for sub in all_subs:
        prefs = sub.notification_preferences or {}
        if notification_type == "TRAFFIC_DELAY" and not prefs.get("traffic_delay", True):
            continue
        if notification_type == "BUS_APPROACHING" and not prefs.get("bus_approaching", True):
            continue
        if notification_type == "ROUTE_DIVERSION" and not prefs.get("route_diversion", True):
            continue
        if notification_type == "TRAFFIC_RECOVERY" and not prefs.get("recovery", True):
            continue

        matches_route = route is not None and sub.route_id == route.id
        matches_bus = bus is not None and sub.bus_id == bus.id
        matches_stop = stop_id is not None and sub.stop_id == stop_id
        matches_global = sub.route_id is None and sub.bus_id is None and sub.stop_id is None
        if matches_route or matches_bus or matches_stop or matches_global:
            matching_user_ids.add(sub.user_id)

    created: list[Notification] = []
    # Also record a public/broadcast notification entry if no specific user subscriptions exist yet,
    # or per-user targeted notifications for subscribed passengers
    targets: list[Optional[str]] = sorted(matching_user_ids) if matching_user_ids else [None]

    for uid in targets:
        if _is_within_cooldown(db, event_id, uid, notification_type, cooldown):
            continue

        tokens: list[str] = []
        if uid:
            tok_rows = db.scalars(
                select(DeviceToken).where(DeviceToken.user_id == uid, DeviceToken.is_active.is_(True))
            ).all()
            tokens = [t.device_token for t in tok_rows]

        status = send_fcm_push(
            tokens,
            title=title,
            body=message,
            data={
                "event_id": event_id,
                "notification_type": notification_type,
                "bus_code": bus.bus_code if bus else "",
                "route_code": route.route_code if route else "",
                "is_simulation": str(is_simulation).lower(),
            },
        )
        notif = Notification(
            user_id=uid,
            bus_id=bus.id if bus else None,
            route_id=route.id if route else None,
            stop_id=stop_id,
            event_id=event_id,
            title=title,
            message=message,
            notification_type=notification_type,
            delivery_status=status,
            is_simulation=is_simulation,
        )
        db.add(notif)
        created.append(notif)

    return created


def evaluate_delay_and_notify(
    db: Session,
    bus: Bus,
    route: Optional[Route],
    eta_summary: dict[str, Any],
    is_simulation: bool = True,
) -> list[Notification]:
    settings = get_settings()
    threshold_s = settings.ETA_DELAY_THRESHOLD
    delay_s = eta_summary.get("max_delay_seconds", 0)
    next_eta_s = eta_summary.get("next_eta_seconds")
    next_ref_s = eta_summary.get("next_reference_eta_seconds")
    next_stop_id = eta_summary.get("next_stop_id")
    traffic_status = eta_summary.get("traffic_status", "NORMAL")

    created: list[Notification] = []
    sim_prefix = "[DEMO SIMULATION] " if is_simulation else ""

    if delay_s >= threshold_s and next_eta_s is not None and next_ref_s is not None:
        pred_min = max(1, round(next_eta_s / 60))
        ref_min = max(1, round(next_ref_s / 60))
        if traffic_status == "BLOCKED":
            msg = (
                f"{sim_prefix}Your selected bus route ({bus.bus_code}) is impacted by a reported road blockage. "
                f"Diversion recommendation active; expected arrival is {pred_min} minutes instead of {ref_min} minutes."
            )
            title = f"{sim_prefix}Route Diversion / Road Blockage Alert"
            ntype = "ROUTE_DIVERSION"
        else:
            msg = (
                f"{sim_prefix}Traffic congestion has been detected along your bus route ({bus.bus_code}). "
                f"Your bus is now expected to arrive in {pred_min} minutes instead of {ref_min} minutes."
            )
            title = f"{sim_prefix}Traffic Delay Alert – {bus.bus_code}"
            ntype = "TRAFFIC_DELAY"

        event_id = f"delay:{bus.bus_code}:{traffic_status}:{route.route_code if route else 'none'}"
        created.extend(
            dispatch_targeted_notifications(
                db,
                bus=bus,
                route=route,
                stop_id=next_stop_id,
                event_id=event_id,
                notification_type=ntype,
                title=title,
                message=msg,
                is_simulation=is_simulation,
            )
        )
    elif next_eta_s is not None and 180 <= next_eta_s <= 330 and delay_s < threshold_s:
        event_id = f"approaching:{bus.bus_code}:{next_stop_id or 'stop'}"
        created.extend(
            dispatch_targeted_notifications(
                db,
                bus=bus,
                route=route,
                stop_id=next_stop_id,
                event_id=event_id,
                notification_type="BUS_APPROACHING",
                title=f"{sim_prefix}Bus Approaching – {bus.bus_code}",
                message=f"{sim_prefix}Your selected bus ({bus.bus_code}) is approximately 5 minutes away from your stop.",
                is_simulation=is_simulation,
            )
        )

    return created
