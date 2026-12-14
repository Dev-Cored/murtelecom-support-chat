from datetime import datetime, timezone
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator


def as_utc(value: datetime) -> datetime:
    # SQLite не хранит часовой пояс; время в базе всегда UTC, помечаем это явно
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


UtcDatetime = Annotated[datetime, AfterValidator(as_utc)]


class UserCreate(BaseModel):
    username: str = Field(
        min_length=3,
        max_length=32,
        pattern=r"^[A-Za-z0-9_]+$",
        description="Латинские буквы, цифры и _",
        examples=["barsik_fan"],
    )
    password: str = Field(min_length=6, max_length=64, examples=["murmur123"])

    @field_validator("username", mode="before")
    @classmethod
    def strip_username(cls, value: str) -> str:
        return value.strip() if isinstance(value, str) else value

    @field_validator("password")
    @classmethod
    def password_fits_bcrypt(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Пароль не может состоять из одних пробелов")
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Пароль слишком длинный")
        return value


class UserLogin(BaseModel):
    username: str = Field(min_length=1, max_length=32, examples=["barsik_fan"])
    password: str = Field(min_length=1, max_length=64, examples=["murmur123"])


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    created_at: UtcDatetime


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class SessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: UtcDatetime


class MessageIn(BaseModel):
    session_id: int = Field(gt=0, examples=[1])
    text: str = Field(max_length=1000, examples=["Интернет тормозит!"])

    @field_validator("text")
    @classmethod
    def text_not_empty(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Сообщение не может быть пустым")
        return value


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sender: str
    text: str
    created_at: UtcDatetime


class ChatReply(BaseModel):
    user_message: MessageOut
    bot_message: MessageOut
    effect: str | None = Field(default=None, description="Спецэффект для фронта: hang — фейковое зависание")
    followup_message: MessageOut | None = Field(
        default=None, description="Сообщение бота, которое фронт покажет после эффекта"
    )
    source: str = Field(default="rules", description="Кто ответил: rules (ключевые слова) или llm (нейросеть)")
    mood: str = Field(default="calm", description="Настроение Мурзи для звука: calm или mad")


class HistoryOut(BaseModel):
    session_id: int
    messages: list[MessageOut]
