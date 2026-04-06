from datetime import datetime
from enum import Enum

from sqlalchemy import (
    DateTime,
    Enum as SAEnum,
    Float,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.sql import func


class Base(DeclarativeBase):
    pass


class Role(str, Enum):
    CUSTOMER = "customer"
    BEAUTICIAN = "beautician"
    ADMIN = "admin"


class BookingStatus(str, Enum):
    REQUESTED = "requested"
    ACCEPTED = "accepted"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[Role] = mapped_column(SAEnum(Role), index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    beautician_profile: Mapped["BeauticianProfile"] = relationship(
        back_populates="user", uselist=False
    )


class BeauticianProfile(Base):
    __tablename__ = "beautician_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"), unique=True, index=True
    )
    full_name: Mapped[str] = mapped_column(String(200))
    bio: Mapped[str] = mapped_column(Text, default="")
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    is_active: Mapped[bool] = mapped_column(default=True)

    user: Mapped[User] = relationship(back_populates="beautician_profile")
    services: Mapped[list["ServiceOffering"]] = relationship(
        back_populates="beautician", cascade="all,delete"
    )
    availability_slots: Mapped[list["AvailabilitySlot"]] = relationship(
        back_populates="beautician", cascade="all,delete"
    )


class ServiceOffering(Base):
    __tablename__ = "service_offerings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    beautician_id: Mapped[int] = mapped_column(
        ForeignKey("beautician_profiles.id"), index=True
    )
    name: Mapped[str] = mapped_column(String(120), index=True)
    price: Mapped[float] = mapped_column(Numeric(10, 2))

    beautician: Mapped[BeauticianProfile] = relationship(back_populates="services")


class AvailabilitySlot(Base):
    __tablename__ = "availability_slots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    beautician_id: Mapped[int] = mapped_column(
        ForeignKey("beautician_profiles.id"), index=True
    )
    start_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    end_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    is_available: Mapped[bool] = mapped_column(default=True, index=True)

    beautician: Mapped[BeauticianProfile] = relationship(
        back_populates="availability_slots"
    )


class Booking(Base):
    __tablename__ = "bookings"
    __table_args__ = (UniqueConstraint("slot_id", name="uq_booking_slot_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    beautician_id: Mapped[int] = mapped_column(
        ForeignKey("beautician_profiles.id"), index=True
    )
    slot_id: Mapped[int] = mapped_column(
        ForeignKey("availability_slots.id"), index=True
    )
    service_name: Mapped[str] = mapped_column(String(120), index=True)
    address: Mapped[str] = mapped_column(String(300))
    customer_latitude: Mapped[float] = mapped_column(Float)
    customer_longitude: Mapped[float] = mapped_column(Float)
    status: Mapped[BookingStatus] = mapped_column(
        SAEnum(BookingStatus), index=True, default=BookingStatus.REQUESTED
    )
    cancellation_reason: Mapped[str | None] = mapped_column(String(300), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    events: Mapped[list["BookingEvent"]] = relationship(
        back_populates="booking", cascade="all,delete"
    )


class BookingEvent(Base):
    __tablename__ = "booking_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    booking_id: Mapped[int] = mapped_column(ForeignKey("bookings.id"), index=True)
    actor_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    from_status: Mapped[BookingStatus | None] = mapped_column(
        SAEnum(BookingStatus), nullable=True
    )
    to_status: Mapped[BookingStatus] = mapped_column(SAEnum(BookingStatus))
    note: Mapped[str | None] = mapped_column(String(300), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    booking: Mapped[Booking] = relationship(back_populates="events")
