from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session
from app.deps import require_roles
from app.models import Booking, BookingEvent, BookingStatus, Role, User
from app.schemas import BookingEventOut, BookingOut

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/bookings", response_model=list[BookingOut])
async def admin_list_bookings(
    status: BookingStatus | None = None,
    customer_id: int | None = Query(default=None, gt=0),
    beautician_id: int | None = Query(default=None, gt=0),
    from_date: datetime | None = None,
    to_date: datetime | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _: User = Depends(require_roles(Role.ADMIN)),
    session: AsyncSession = Depends(get_session),
) -> list[BookingOut]:
    filters = []
    if status:
        filters.append(Booking.status == status)
    if customer_id:
        filters.append(Booking.customer_id == customer_id)
    if beautician_id:
        filters.append(Booking.beautician_id == beautician_id)
    if from_date:
        filters.append(Booking.created_at >= from_date)
    if to_date:
        filters.append(Booking.created_at <= to_date)

    stmt = (
        select(Booking).order_by(Booking.created_at.desc()).offset(offset).limit(limit)
    )
    if filters:
        stmt = stmt.where(and_(*filters))

    result = await session.execute(stmt)
    return [BookingOut.model_validate(item) for item in result.scalars().all()]


@router.get("/bookings/{booking_id}/events", response_model=list[BookingEventOut])
async def admin_booking_events(
    booking_id: int,
    _: User = Depends(require_roles(Role.ADMIN)),
    session: AsyncSession = Depends(get_session),
) -> list[BookingEventOut]:
    result = await session.execute(
        select(BookingEvent)
        .where(BookingEvent.booking_id == booking_id)
        .order_by(BookingEvent.created_at.asc())
    )
    return [BookingEventOut.model_validate(item) for item in result.scalars().all()]
