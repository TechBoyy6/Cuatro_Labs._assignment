import asyncio
import math
from datetime import datetime, timedelta

from fastapi import status
from sqlalchemy import and_, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    AppException,
    ForbiddenError,
    NotFoundError,
    ValidationError,
)
from app.models import (
    AvailabilitySlot,
    BeauticianProfile,
    Booking,
    BookingEvent,
    BookingStatus,
    Role,
    ServiceOffering,
    User,
)
from app.schemas import BookingCreateRequest


def _distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius = 6371.0
    d_lat = math.radians(lat2 - lat1)
    d_lon = math.radians(lon2 - lon1)
    a = (
        math.sin(d_lat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(d_lon / 2) ** 2
    )
    return 2 * radius * math.asin(math.sqrt(a))


TRANSITIONS: dict[BookingStatus, set[BookingStatus]] = {
    BookingStatus.REQUESTED: {BookingStatus.ACCEPTED, BookingStatus.CANCELLED},
    BookingStatus.ACCEPTED: {BookingStatus.IN_PROGRESS, BookingStatus.CANCELLED},
    BookingStatus.IN_PROGRESS: {BookingStatus.COMPLETED},
    BookingStatus.COMPLETED: set(),
    BookingStatus.CANCELLED: set(),
}


class BookingService:
    _beautician_locks: dict[tuple[int, int], asyncio.Lock] = {}
    _active_statuses = [
        BookingStatus.REQUESTED,
        BookingStatus.ACCEPTED,
        BookingStatus.IN_PROGRESS,
    ]

    def __init__(self, session: AsyncSession):
        self.session = session

    @classmethod
    def _get_beautician_lock(cls, beautician_id: int) -> asyncio.Lock:
        loop_id = id(asyncio.get_running_loop())
        key = (loop_id, beautician_id)
        if key not in cls._beautician_locks:
            cls._beautician_locks[key] = asyncio.Lock()
        return cls._beautician_locks[key]

    @staticmethod
    def _within_working_hours(payload: BookingCreateRequest) -> bool:
        start_hour = payload.desired_start.hour
        end_hour = payload.desired_end.hour + (
            1 if payload.desired_end.minute > 0 else 0
        )
        return start_hour >= 10 and end_hour <= 17

    @staticmethod
    def _within_working_range(start: datetime, end: datetime) -> bool:
        start_hour = start.hour
        end_hour = end.hour + (1 if end.minute > 0 else 0)
        return start_hour >= 10 and end_hour <= 17

    async def _service_beauticians(self, service_name: str) -> list[BeauticianProfile]:
        stmt = (
            select(BeauticianProfile)
            .join(
                ServiceOffering, ServiceOffering.beautician_id == BeauticianProfile.id
            )
            .where(
                and_(
                    BeauticianProfile.is_active.is_(True),
                    func.lower(ServiceOffering.name) == func.lower(service_name),
                )
            )
            .distinct()
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def _busy_beautician_ids(self, start: datetime, end: datetime) -> set[int]:
        overlap_query = (
            select(Booking.beautician_id)
            .join(AvailabilitySlot, AvailabilitySlot.id == Booking.slot_id)
            .where(
                and_(
                    Booking.status.in_(self._active_statuses),
                    AvailabilitySlot.start_time < end,
                    AvailabilitySlot.end_time > start,
                )
            )
            .distinct()
        )
        overlap_result = await self.session.execute(overlap_query)
        return {item[0] for item in overlap_result.all()}

    async def _suggest_windows(
        self,
        service_name: str,
        desired_start: datetime,
        desired_end: datetime,
        limit: int = 3,
    ) -> list[str]:
        duration = desired_end - desired_start
        if desired_start.tzinfo is not None:
            now = datetime.now(tz=desired_start.tzinfo).replace(microsecond=0)
        else:
            now = datetime.utcnow().replace(microsecond=0)
        cursor = max(now, desired_start)
        suggestions: list[str] = []
        providers = await self._service_beauticians(service_name)
        if not providers:
            return suggestions

        for _ in range(48):
            if len(suggestions) >= limit:
                break
            candidate_start = cursor.replace(minute=0, second=0, microsecond=0)
            candidate_end = candidate_start + duration
            cursor = candidate_start + timedelta(hours=1)

            if not self._within_working_range(candidate_start, candidate_end):
                continue

            busy_ids = await self._busy_beautician_ids(candidate_start, candidate_end)
            if any(profile.id not in busy_ids for profile in providers):
                suggestions.append(
                    f"{candidate_start.isoformat()} to {candidate_end.isoformat()}"
                )

        return suggestions

    async def check_availability(
        self,
        service_name: str,
        desired_start: datetime,
        desired_end: datetime,
    ) -> dict:
        if desired_end <= desired_start:
            return {
                "available": False,
                "candidate_count": 0,
                "message": "desired_end must be after desired_start",
                "suggested_windows": [],
            }

        if not self._within_working_range(desired_start, desired_end):
            return {
                "available": False,
                "candidate_count": 0,
                "message": "Requested time must be within working hours (10:00-17:00)",
                "suggested_windows": [],
            }

        providers = await self._service_beauticians(service_name)
        if not providers:
            return {
                "available": False,
                "candidate_count": 0,
                "message": "No active beautician found for requested service",
                "suggested_windows": [],
            }

        busy_ids = await self._busy_beautician_ids(desired_start, desired_end)
        available_count = sum(1 for profile in providers if profile.id not in busy_ids)
        if available_count > 0:
            return {
                "available": True,
                "candidate_count": available_count,
                "message": "Beautician available for requested service and time",
                "suggested_windows": [],
            }

        suggestions = await self._suggest_windows(
            service_name, desired_start, desired_end
        )
        return {
            "available": False,
            "candidate_count": 0,
            "message": "No beautician available for requested time",
            "suggested_windows": suggestions,
        }

    async def create_booking(
        self, customer: User, payload: BookingCreateRequest
    ) -> Booking:
        if payload.desired_end <= payload.desired_start:
            raise ValidationError("desired_end must be after desired_start")

        if not self._within_working_hours(payload):
            raise ValidationError(
                "Requested time must be within beautician working hours (10:00-17:00)"
            )

        beauticians = await self._service_beauticians(payload.service_name)
        if not beauticians:
            raise AppException(
                status_code=status.HTTP_409_CONFLICT,
                code="NO_SERVICE_PROVIDER",
                detail="No active beautician found for requested service",
            )

        ranked = sorted(
            beauticians,
            key=lambda profile: _distance_km(
                payload.latitude,
                payload.longitude,
                profile.latitude,
                profile.longitude,
            ),
        )

        for beautician in ranked:
            lock = self._get_beautician_lock(beautician.id)
            async with lock:
                overlap_query = (
                    select(Booking.id)
                    .join(AvailabilitySlot, AvailabilitySlot.id == Booking.slot_id)
                    .where(
                        and_(
                            Booking.beautician_id == beautician.id,
                            Booking.status.in_(self._active_statuses),
                            AvailabilitySlot.start_time < payload.desired_end,
                            AvailabilitySlot.end_time > payload.desired_start,
                        )
                    )
                    .limit(1)
                )
                overlap_result = await self.session.execute(overlap_query)
                if overlap_result.scalar_one_or_none() is not None:
                    continue

                slot = AvailabilitySlot(
                    beautician_id=beautician.id,
                    start_time=payload.desired_start,
                    end_time=payload.desired_end,
                    is_available=False,
                )
                self.session.add(slot)
                await self.session.flush()

                booking = Booking(
                    customer_id=customer.id,
                    beautician_id=beautician.id,
                    slot_id=slot.id,
                    service_name=payload.service_name,
                    address=payload.address,
                    customer_latitude=payload.latitude,
                    customer_longitude=payload.longitude,
                    status=BookingStatus.REQUESTED,
                )
                self.session.add(booking)

                try:
                    await self.session.flush()
                    event = BookingEvent(
                        booking_id=booking.id,
                        actor_id=customer.id,
                        from_status=None,
                        to_status=BookingStatus.REQUESTED,
                        note="Booking created",
                    )
                    self.session.add(event)
                    await self.session.commit()
                    await self.session.refresh(booking)
                    return booking
                except IntegrityError:
                    await self.session.rollback()
                    continue

        suggestions = await self._suggest_windows(
            payload.service_name, payload.desired_start, payload.desired_end
        )
        detail = "No beautician available for requested window"
        if suggestions:
            detail = f"{detail}. Try one of these windows: {'; '.join(suggestions)}"
        raise AppException(
            status_code=status.HTTP_409_CONFLICT,
            code="NO_SLOT_AT_COMMIT",
            detail=detail,
        )

    async def list_bookings_for_user(self, user: User) -> list[Booking]:
        if user.role == Role.CUSTOMER:
            result = await self.session.execute(
                select(Booking).where(Booking.customer_id == user.id)
            )
            return list(result.scalars().all())

        if user.role == Role.BEAUTICIAN:
            profile_result = await self.session.execute(
                select(BeauticianProfile).where(BeauticianProfile.user_id == user.id)
            )
            profile = profile_result.scalar_one_or_none()
            if not profile:
                raise NotFoundError("Beautician profile not found")
            result = await self.session.execute(
                select(Booking).where(Booking.beautician_id == profile.id)
            )
            return list(result.scalars().all())

        result = await self.session.execute(select(Booking))
        return list(result.scalars().all())

    async def update_status(
        self,
        booking_id: int,
        actor: User,
        target_status: BookingStatus,
        reason: str | None,
    ) -> Booking:
        result = await self.session.execute(
            select(Booking).where(Booking.id == booking_id)
        )
        booking = result.scalar_one_or_none()
        if not booking:
            raise NotFoundError("Booking not found")

        current = booking.status
        if target_status not in TRANSITIONS[current]:
            raise ValidationError(
                f"Invalid transition from {current.value} to {target_status.value}"
            )

        await self._enforce_actor_rules(booking, actor, target_status)

        booking.status = target_status
        if target_status == BookingStatus.CANCELLED:
            booking.cancellation_reason = reason or "Cancelled"

        event = BookingEvent(
            booking_id=booking.id,
            actor_id=actor.id,
            from_status=current,
            to_status=target_status,
            note=reason,
        )
        self.session.add(event)
        await self.session.commit()
        await self.session.refresh(booking)
        return booking

    async def _enforce_actor_rules(
        self, booking: Booking, actor: User, target_status: BookingStatus
    ) -> None:
        if actor.role == Role.ADMIN:
            return

        if actor.role == Role.CUSTOMER:
            if booking.customer_id != actor.id:
                raise ForbiddenError("Customer cannot update this booking")
            if target_status != BookingStatus.CANCELLED:
                raise ForbiddenError("Customer can only cancel booking")
            return

        if actor.role == Role.BEAUTICIAN:
            profile_result = await self.session.execute(
                select(BeauticianProfile).where(BeauticianProfile.user_id == actor.id)
            )
            profile = profile_result.scalar_one_or_none()
            if not profile or booking.beautician_id != profile.id:
                raise ForbiddenError("Beautician cannot update this booking")
            if target_status not in {
                BookingStatus.ACCEPTED,
                BookingStatus.IN_PROGRESS,
                BookingStatus.COMPLETED,
                BookingStatus.CANCELLED,
            }:
                raise ForbiddenError("Invalid status update for beautician")
            return

        raise ForbiddenError("Unknown role")
