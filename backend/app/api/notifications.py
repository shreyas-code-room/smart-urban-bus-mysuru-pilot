from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import get_current_user, get_optional_user, require_roles
from app.database.session import get_db
from app.models.domain import (
    AuditLog,
    Bus,
    BusStop,
    DeviceToken,
    Notification,
    Route,
    User,
    UserSubscription,
)
from app.schemas.domain import (
    AnnouncementCreate,
    DeviceTokenCreate,
    DeviceTokenOut,
    NotificationOut,
    SubscriptionCreate,
    SubscriptionOut,
)
from app.services.notification_service import dispatch_targeted_notifications
from app.websocket.manager import ws_manager

router = APIRouter(prefix="/api/notifications", tags=["Notifications & Subscriptions"])


@router.get("", response_model=list[NotificationOut])
def list_notifications(
    limit: int = Query(default=50, ge=1, le=200),
    route_id: Optional[str] = Query(default=None),
    bus_id: Optional[str] = Query(default=None),
    current_user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    stmt = select(Notification).order_by(Notification.sent_at.desc()).limit(limit)
    if route_id:
        stmt = stmt.where(Notification.route_id == route_id)
    if bus_id:
        stmt = stmt.where(Notification.bus_id == bus_id)
    if current_user is None:
        stmt = stmt.where(Notification.user_id.is_(None))
    elif current_user.role == "passenger":
        stmt = stmt.where((Notification.user_id == current_user.id) | (Notification.user_id.is_(None)))
    rows = db.scalars(stmt).all()
    return [NotificationOut.model_validate(r) for r in rows]


@router.get("/subscriptions", response_model=list[SubscriptionOut])
def list_subscriptions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = db.scalars(
        select(UserSubscription)
        .where(UserSubscription.user_id == current_user.id)
        .order_by(UserSubscription.created_at.desc())
    ).all()
    return [SubscriptionOut.model_validate(r) for r in rows]


@router.post("/subscriptions", response_model=SubscriptionOut, status_code=status.HTTP_201_CREATED)
def create_subscription(
    payload: SubscriptionCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.route_id and not db.get(Route, payload.route_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Route not found")
    if payload.stop_id and not db.get(BusStop, payload.stop_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stop not found")
    if payload.bus_id and not db.get(Bus, payload.bus_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bus not found")

    sub = UserSubscription(
        user_id=current_user.id,
        route_id=payload.route_id,
        stop_id=payload.stop_id,
        bus_id=payload.bus_id,
        notification_preferences=payload.notification_preferences,
    )
    db.add(sub)
    db.commit()
    db.refresh(sub)
    return SubscriptionOut.model_validate(sub)


@router.delete("/subscriptions/{sub_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_subscription(
    sub_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sub = db.get(UserSubscription, sub_id)
    if not sub:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subscription not found")
    if sub.user_id != current_user.id and current_user.role not in ("admin", "operator"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot delete another user's subscription")
    db.delete(sub)
    db.commit()


@router.post("/device-token", response_model=DeviceTokenOut, status_code=status.HTTP_201_CREATED)
def register_device_token(
    payload: DeviceTokenCreate,
    current_user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    existing = db.scalars(
        select(DeviceToken).where(DeviceToken.device_token == payload.device_token)
    ).first()
    if existing:
        existing.platform = payload.platform
        existing.is_active = True
        if current_user:
            existing.user_id = current_user.id
        db.commit()
        db.refresh(existing)
        return DeviceTokenOut.model_validate(existing)

    tok = DeviceToken(
        user_id=current_user.id if current_user else None,
        device_token=payload.device_token,
        platform=payload.platform,
        is_active=True,
    )
    db.add(tok)
    db.commit()
    db.refresh(tok)
    return DeviceTokenOut.model_validate(tok)


@router.post("/announcements", response_model=list[NotificationOut], status_code=status.HTTP_201_CREATED)
async def create_announcement(
    payload: AnnouncementCreate,
    current_user: User = Depends(require_roles("admin", "operator")),
    db: Session = Depends(get_db),
):
    route = db.get(Route, payload.route_id) if payload.route_id else None
    bus = db.get(Bus, payload.bus_id) if payload.bus_id else None
    import uuid

    created = dispatch_targeted_notifications(
        db,
        bus=bus,
        route=route,
        stop_id=payload.stop_id,
        event_id=f"announce:{uuid.uuid4()}",
        notification_type=payload.notification_type,
        title=payload.title,
        message=payload.message,
        is_simulation=payload.is_simulation,
    )
    db.add(
        AuditLog(
            user_id=current_user.id,
            action="ANNOUNCEMENT_SENT",
            entity_type="notification",
            entity_id=created[0].id if created else None,
            event_metadata={"title": payload.title, "count": len(created)},
        )
    )
    db.commit()
    for n in created:
        db.refresh(n)
        await ws_manager.broadcast_event(
            event_type="notification.created",
            entity_type="notification",
            entity_id=n.id,
            payload={
                "id": n.id,
                "title": n.title,
                "message": n.message,
                "notification_type": n.notification_type,
                "is_simulation": n.is_simulation,
            },
            source_type="OPERATOR_REPORTED",
            simulation_flag=n.is_simulation,
        )
    return [NotificationOut.model_validate(n) for n in created]
