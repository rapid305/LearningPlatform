from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID

import jwt
from fastapi import APIRouter, Depends, FastAPI, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jwt.exceptions import InvalidTokenError
from pwdlib import PasswordHash
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from db.connection import get_session
from models.roles_model import Role, UserRoles
from models.teachers_model import Teacher
from models.users_model import User
from repository.user_repository import UserRepository
from schemas.login_schemas import Token, TokenData
from schemas.user_schemas import User as UserCreate, UserLogin, UserResponse
from config.auth_config import AuthSettings

auth_settings = AuthSettings()
SECRET_KEY = auth_settings.secret_key.get_secret_value()
ALGORITHM = auth_settings.algorithm
ACCESS_TOKEN_EXPIRE_MINUTES = auth_settings.access_token_expire_minutes

password_hash = PasswordHash.recommended()
oauth2_scheme = OAuth2PasswordBearer(tokenUrl=auth_settings.token_url)

router = APIRouter()
app = FastAPI()
app.include_router(router)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return password_hash.verify(plain_password, hashed_password)
    except (ValueError, TypeError):
        return False


def get_password_hash(password: str) -> str:
    return password_hash.hash(password)


def create_access_token(data: dict, expires_delta: timedelta | None = None) -> str:
    expire = datetime.now(UTC) + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode = {**data, "exp": expire}
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


async def authenticate_user(repository: UserRepository, email: str, password: str) -> User | None:
    user = await repository.get_by_email(email)
    if user is None:
        return None
    hashed_password = getattr(user, "password_hash")
    if not verify_password(password, hashed_password):
        return None
    return user


async def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    repository: Annotated[UserRepository, Depends(UserRepository)],
) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        email = payload.get("sub")
        if email is None:
            raise credentials_exception
        TokenData(username=email)
    except (InvalidTokenError, ValueError):
        raise credentials_exception

    user = await repository.get_by_email(email)
    if user is None:
        raise credentials_exception
    return user


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(
    user_data: UserCreate,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    repository = UserRepository(session)
    email = user_data.email.strip().lower()
    if await repository.get_by_email(email):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="User already exists")

    requested_role = UserRoles.TEACHER if user_data.role == "teacher" else UserRoles.STUDENT
    result = await session.execute(select(Role).where(Role.roles == requested_role))
    role = result.scalar_one_or_none()
    if role is None:
        role = Role(roles=requested_role)
        session.add(role)
        await session.flush()

    user = User(
        role_id=UUID(str(role.id)),
        email=email,
        password_hash=get_password_hash(user_data.password),
        first_name=user_data.first_name,
        last_name=user_data.last_name,
        age=user_data.age,
    )
    user = await repository.create(user)
    if requested_role == UserRoles.TEACHER:
        teacher = Teacher(user_id=user.id)
        session.add(teacher)
        await session.commit()
    return user


@router.post("/login", response_model=Token)
async def login_json(
    credentials: UserLogin,
    repository: Annotated[UserRepository, Depends(UserRepository)],
) -> Token:
    user = await authenticate_user(repository, credentials.email.strip().lower(), credentials.password)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token = create_access_token({"sub": user.email})
    return Token(access_token=access_token, token_type="bearer")


@router.post("/token", response_model=Token)
async def login_for_access_token(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    repository: Annotated[UserRepository, Depends(UserRepository)],
) -> Token:
    user = await authenticate_user(repository, form_data.username.strip().lower(), form_data.password)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return Token(access_token=create_access_token({"sub": user.email}), token_type="bearer")


@router.get("/users/me", response_model=UserResponse)
async def read_users_me(current_user: Annotated[User, Depends(get_current_user)]) -> User:
    return current_user
