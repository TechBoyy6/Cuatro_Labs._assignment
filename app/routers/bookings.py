from datetime import datetime

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session
from app.deps import require_roles
from app.models import Role, User
from app.schemas import (
    BookingAvailabilityOut,
    BookingCreateRequest,
    BookingOut,
    BookingUpdateRequest,
)
from app.services.booking_service import BookingService

router = APIRouter(prefix="/bookings", tags=["bookings"])


@router.get("/availability", response_model=BookingAvailabilityOut)
async def booking_availability(
    service_name: str = Query(min_length=2, max_length=120),
    desired_start: datetime = Query(),
    desired_end: datetime = Query(),
    _: User = Depends(require_roles(Role.CUSTOMER, Role.ADMIN)),
    session: AsyncSession = Depends(get_session),
) -> BookingAvailabilityOut:
    service = BookingService(session)
    result = await service.check_availability(service_name, desired_start, desired_end)
    return BookingAvailabilityOut.model_validate(result)


@router.post("", response_model=BookingOut)
async def create_booking(
    payload: BookingCreateRequest,
    user: User = Depends(require_roles(Role.CUSTOMER)),
    session: AsyncSession = Depends(get_session),
) -> BookingOut:
    service = BookingService(session)
    booking = await service.create_booking(user, payload)
    return BookingOut.model_validate(booking)


@router.get("/me", response_model=list[BookingOut])
async def my_bookings(
    user: User = Depends(require_roles(Role.CUSTOMER, Role.BEAUTICIAN, Role.ADMIN)),
    session: AsyncSession = Depends(get_session),
) -> list[BookingOut]:
    service = BookingService(session)
    bookings = await service.list_bookings_for_user(user)
    return [BookingOut.model_validate(b) for b in bookings]


@router.patch("/{booking_id}/status", response_model=BookingOut)
async def update_booking_status(
    payload: BookingUpdateRequest,
    booking_id: int = Path(gt=0),
    user: User = Depends(require_roles(Role.CUSTOMER, Role.BEAUTICIAN, Role.ADMIN)),
    session: AsyncSession = Depends(get_session),
) -> BookingOut:
    service = BookingService(session)
    booking = await service.update_status(
        booking_id, user, payload.status, payload.reason
    )
    return BookingOut.model_validate(booking)
