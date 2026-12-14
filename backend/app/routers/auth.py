import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.deps import get_current_user
from app.models import User
from app.schemas import Token, UserCreate, UserLogin, UserOut
from app.security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["авторизация"])
logger = logging.getLogger("murtelecom.auth")


@router.post(
    "/register",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
    summary="Регистрация",
    responses={409: {"description": "Логин уже занят"}},
)
async def register(data: UserCreate, db: AsyncSession = Depends(get_db)) -> User:
    """Создаёт пользователя. Пароль сохраняется только в виде bcrypt-хеша."""
    taken = await db.scalar(select(User).where(User.username == data.username))
    if taken:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Такой логин уже занят")

    user = User(username=data.username, password_hash=hash_password(data.password))
    db.add(user)
    await db.commit()
    await db.refresh(user)
    logger.info("Зарегистрирован пользователь %s (id=%s)", user.username, user.id)
    return user


@router.post(
    "/login",
    response_model=Token,
    summary="Вход, выдаёт JWT",
    responses={401: {"description": "Неверный логин или пароль"}},
)
async def login(data: UserLogin, db: AsyncSession = Depends(get_db)) -> Token:
    """Проверяет логин и пароль и возвращает токен для заголовка `Authorization: Bearer <токен>`."""
    user = await db.scalar(select(User).where(User.username == data.username.strip()))
    if user is None or not verify_password(data.password, user.password_hash):
        logger.warning("Неудачный вход для логина %s", data.username)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Неверный логин или пароль")
    return Token(access_token=create_access_token(user.id))


@router.get("/me", response_model=UserOut, summary="Текущий пользователь")
async def me(user: User = Depends(get_current_user)) -> User:
    """Возвращает пользователя по токену. Фронт так проверяет, что токен ещё действует."""
    return user
