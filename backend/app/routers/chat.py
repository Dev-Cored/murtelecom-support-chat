import logging

from fastapi import APIRouter, Depends, Path, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot import get_bot_reply, is_rules_only
from app.db import get_db
from app.deps import get_current_user, get_owned_session
from app.insults import is_insult
from app.llm import ask_llm
from app.models import ChatSession, Message, User
from app.schemas import ChatReply, HistoryOut, MessageIn, SessionOut

router = APIRouter(prefix="/chat", tags=["чат"])
logger = logging.getLogger("murtelecom.chat")

ERRORS = {
    401: {"description": "Нет токена или он недействителен"},
    403: {"description": "Сессия принадлежит другому пользователю"},
    404: {"description": "Сессия не найдена"},
}


HISTORY_USER_MESSAGES = 5  # сколько последних сообщений пользователя (и ответов на них) видит нейросеть


def recent_history(previous: list, user_messages: int = HISTORY_USER_MESSAGES) -> list[tuple[str, str]]:
    """Хвост переписки, начиная с N-го с конца сообщения пользователя."""
    history = [tuple(row) for row in previous]
    user_positions = [i for i, (sender, _) in enumerate(history) if sender == "user"]
    if len(user_positions) <= user_messages:
        return history
    return history[user_positions[-user_messages]:]


@router.post(
    "/session",
    response_model=SessionOut,
    status_code=status.HTTP_201_CREATED,
    summary="Создать сессию диалога",
    responses={401: ERRORS[401]},
)
async def create_session(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ChatSession:
    """Начинает новый диалог с Мурзей для текущего пользователя."""
    chat_session = ChatSession(user_id=user.id)
    db.add(chat_session)
    await db.commit()
    await db.refresh(chat_session)
    logger.info("Пользователь %s начал сессию %s", user.id, chat_session.id)
    return chat_session


@router.post("/message", response_model=ChatReply, summary="Отправить сообщение", responses=ERRORS)
async def send_message(
    data: MessageIn,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ChatReply:
    """Сохраняет сообщение пользователя и ответ бота и возвращает оба."""
    chat_session = await get_owned_session(data.session_id, db, user)

    previous = (
        await db.execute(
            select(Message.sender, Message.text)
            .where(Message.session_id == chat_session.id)
            .order_by(Message.id)
        )
    ).all()
    # Мурзя помнит, обижали ли его раньше в этой сессии
    insults_before = sum(is_insult(text) for sender, text in previous if sender == "user")
    client_ip = request.client.host if request.client else "неизвестен"
    reply = get_bot_reply(data.text, insults_before=insults_before, client_ip=client_ip)

    # на грубость (обида, месть, зависание), просьбы о коде и попытки выйти из образа
    # отвечают правила, на остальное - нейросеть, если она доступна
    if not is_insult(data.text) and not is_rules_only(data.text):
        rules_mood = reply.mood
        reply = await ask_llm(recent_history(previous), data.text) or reply
        if rules_mood == "mad":  # на жалобы Мурзя ворчит, даже если нейросеть решила иначе
            reply.mood = "mad"

    user_message = Message(session_id=chat_session.id, sender="user", text=data.text)
    bot_message = Message(session_id=chat_session.id, sender="bot", text=reply.text)
    new_messages = [user_message, bot_message]
    followup_message = None
    if reply.followup:
        followup_message = Message(session_id=chat_session.id, sender="bot", text=reply.followup)
        new_messages.append(followup_message)
    db.add_all(new_messages)
    await db.commit()

    if reply.effect:
        logger.info("Мурзя обиделся в сессии %s и включил эффект %s", chat_session.id, reply.effect)
    return ChatReply(
        user_message=user_message,
        bot_message=bot_message,
        effect=reply.effect,
        followup_message=followup_message,
        source=reply.source,
        mood=reply.mood,
    )


@router.get(
    "/history/{session_id}",
    response_model=HistoryOut,
    summary="История диалога",
    responses=ERRORS,
)
async def get_history(
    session_id: int = Path(gt=0, description="ID сессии"),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> HistoryOut:
    """Все сообщения сессии по порядку. Доступно только владельцу сессии."""
    await get_owned_session(session_id, db, user)
    result = await db.scalars(
        select(Message).where(Message.session_id == session_id).order_by(Message.id)
    )
    return HistoryOut(session_id=session_id, messages=list(result))
