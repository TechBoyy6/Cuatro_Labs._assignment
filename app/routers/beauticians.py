from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session
from app.deps import require_roles
from app.models import Role, User
from app.schemas import (
    BeauticianProfileOut,
    BeauticianProfileUpsert,
    LocationUpdate,
    PublicServiceOut,
    ServiceCreate,
    ServiceOut,
)
from app.services.beautician_service import BeauticianService

router = APIRouter(prefix="/beauticians", tags=["beauticians"])


@router.get("/services", response_model=list[PublicServiceOut])
async def list_public_services(
    session: AsyncSession = Depends(get_session),
) -> list[PublicServiceOut]:
    service = BeauticianService(session)
    rows = await service.list_public_services()
    return [PublicServiceOut.model_validate(row) for row in rows]


@router.put("/me/profile", response_model=BeauticianProfileOut)
async def upsert_profile(
    payload: BeauticianProfileUpsert,
    user: User = Depends(require_roles(Role.BEAUTICIAN)),
    session: AsyncSession = Depends(get_session),
) -> BeauticianProfileOut:
    service = BeauticianService(session)
    profile = await service.upsert_profile(user, payload)
    return BeauticianProfileOut.model_validate(profile)


@router.post("/me/services", response_model=ServiceOut)
async def add_service(
    payload: ServiceCreate,
    user: User = Depends(require_roles(Role.BEAUTICIAN)),
    session: AsyncSession = Depends(get_session),
) -> ServiceOut:
    service = BeauticianService(session)
    record = await service.add_service(user, payload)
    return ServiceOut.model_validate(record)


@router.get("/me/services", response_model=list[ServiceOut])
async def list_services(
    user: User = Depends(require_roles(Role.BEAUTICIAN)),
    session: AsyncSession = Depends(get_session),
) -> list[ServiceOut]:
    service = BeauticianService(session)
    records = await service.list_services(user)
    return [ServiceOut.model_validate(item) for item in records]


@router.patch("/me/location", response_model=BeauticianProfileOut)
async def update_location(
    payload: LocationUpdate,
    user: User = Depends(require_roles(Role.BEAUTICIAN)),
    session: AsyncSession = Depends(get_session),
) -> BeauticianProfileOut:
    service = BeauticianService(session)
    profile = await service.update_location(user, payload)
    return BeauticianProfileOut.model_validate(profile)
