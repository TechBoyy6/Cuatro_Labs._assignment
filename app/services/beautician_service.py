from sqlalchemy import distinct, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models import BeauticianProfile, ServiceOffering, User
from app.schemas import (
    BeauticianProfileUpsert,
    LocationUpdate,
    ServiceCreate,
)


class BeauticianService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def upsert_profile(
        self, user: User, payload: BeauticianProfileUpsert
    ) -> BeauticianProfile:
        result = await self.session.execute(
            select(BeauticianProfile).where(BeauticianProfile.user_id == user.id)
        )
        profile = result.scalar_one_or_none()
        if not profile:
            profile = BeauticianProfile(user_id=user.id, **payload.model_dump())
            self.session.add(profile)
        else:
            for key, value in payload.model_dump().items():
                setattr(profile, key, value)

        await self.session.commit()
        await self.session.refresh(profile)
        return profile

    async def get_profile_for_user(self, user_id: int) -> BeauticianProfile:
        result = await self.session.execute(
            select(BeauticianProfile).where(BeauticianProfile.user_id == user_id)
        )
        profile = result.scalar_one_or_none()
        if not profile:
            raise NotFoundError("Beautician profile not found")
        return profile

    async def add_service(self, user: User, payload: ServiceCreate) -> ServiceOffering:
        profile = await self.get_profile_for_user(user.id)
        service = ServiceOffering(beautician_id=profile.id, **payload.model_dump())
        self.session.add(service)
        await self.session.commit()
        await self.session.refresh(service)
        return service

    async def list_services(self, user: User) -> list[ServiceOffering]:
        profile = await self.get_profile_for_user(user.id)
        result = await self.session.execute(
            select(ServiceOffering).where(ServiceOffering.beautician_id == profile.id)
        )
        return list(result.scalars().all())

    async def update_location(
        self, user: User, payload: LocationUpdate
    ) -> BeauticianProfile:
        profile = await self.get_profile_for_user(user.id)
        profile.latitude = payload.latitude
        profile.longitude = payload.longitude
        await self.session.commit()
        await self.session.refresh(profile)
        return profile

    async def list_public_services(self) -> list[dict]:
        stmt = (
            select(
                ServiceOffering.name.label("name"),
                func.min(ServiceOffering.price).label("min_price"),
                func.count(distinct(ServiceOffering.beautician_id)).label(
                    "beautician_count"
                ),
            )
            .join(
                BeauticianProfile, BeauticianProfile.id == ServiceOffering.beautician_id
            )
            .where(BeauticianProfile.is_active.is_(True))
            .group_by(ServiceOffering.name)
            .order_by(ServiceOffering.name.asc())
        )
        result = await self.session.execute(stmt)
        rows = result.all()
        return [
            {
                "name": row.name,
                "min_price": float(row.min_price),
                "beautician_count": int(row.beautician_count),
            }
            for row in rows
        ]
