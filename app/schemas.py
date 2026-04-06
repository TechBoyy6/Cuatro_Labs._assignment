from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models import BookingStatus, Role


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class SignupRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    role: Role


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    role: Role


class BeauticianProfileUpsert(BaseModel):
    full_name: str = Field(min_length=2, max_length=200)
    bio: str = Field(default="", max_length=1000)
    latitude: float
    longitude: float


class BeauticianProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    full_name: str
    bio: str
    latitude: float
    longitude: float
    is_active: bool


class ServiceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    price: float = Field(gt=0)


class ServiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    beautician_id: int
    name: str
    price: float


class PublicServiceOut(BaseModel):
    name: str
    min_price: float
    beautician_count: int


class LocationUpdate(BaseModel):
    latitude: float
    longitude: float


class BookingCreateRequest(BaseModel):
    service_name: str = Field(min_length=2, max_length=120)
    address: str = Field(min_length=5, max_length=300)
    desired_start: datetime
    desired_end: datetime
    latitude: float
    longitude: float


class BookingUpdateRequest(BaseModel):
    status: BookingStatus
    reason: str | None = Field(default=None, max_length=300)


class BookingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    customer_id: int
    beautician_id: int
    slot_id: int
    service_name: str
    address: str
    status: BookingStatus
    cancellation_reason: str | None
    created_at: datetime
    updated_at: datetime


class BookingAvailabilityOut(BaseModel):
    available: bool
    candidate_count: int
    message: str
    suggested_windows: list[str] = []


class BookingEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    booking_id: int
    actor_id: int
    from_status: BookingStatus | None
    to_status: BookingStatus
    note: str | None
    created_at: datetime


class ErrorResponse(BaseModel):
    code: str
    detail: str
