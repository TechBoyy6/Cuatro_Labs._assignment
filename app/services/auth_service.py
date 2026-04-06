from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, UnauthorizedError
from app.core.security import create_access_token, hash_password, verify_password
from app.models import User
from app.schemas import LoginRequest, SignupRequest, TokenResponse, UserOut


class AuthService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def signup(self, payload: SignupRequest) -> UserOut:
        existing = await self.session.execute(
            select(User).where(User.email == payload.email)
        )
        if existing.scalar_one_or_none():
            raise ConflictError("Email already registered")

        user = User(
            email=payload.email,
            password_hash=hash_password(payload.password),
            role=payload.role,
        )
        self.session.add(user)
        await self.session.commit()
        await self.session.refresh(user)
        return UserOut.model_validate(user)

    async def login(self, payload: LoginRequest) -> TokenResponse:
        result = await self.session.execute(
            select(User).where(User.email == payload.email)
        )
        user = result.scalar_one_or_none()
        if not user or not verify_password(payload.password, user.password_hash):
            raise UnauthorizedError("Invalid credentials")

        token = create_access_token(subject=str(user.id), role=user.role.value)
        return TokenResponse(access_token=token)
