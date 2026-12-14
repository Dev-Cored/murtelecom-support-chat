from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.models import ChatSession, User
from app.security import decode_access_token

bearer = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: AsyncSession = Depends(get_db),
) -> User:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Нужно войти в аккаунт",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise unauthorized

    user_id = decode_access_token(credentials.credentials)
    if user_id is None:
        raise unauthorized

    user = await db.get(User, user_id)
    if user is None:
        raise unauthorized
    return user


async def get_owned_session(
    session_id: int,
    db: AsyncSession,
    user: User,
) -> ChatSession:
    chat_session = await db.get(ChatSession, session_id)
    if chat_session is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Сессия не найдена")
    if chat_session.user_id != user.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Это не ваша сессия")
    return chat_session
