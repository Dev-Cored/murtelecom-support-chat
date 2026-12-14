"""Ответы Мурзи от нейросети через OpenAI-совместимый API.

Если адрес не задан, сервер не отвечает или прислал что-то не то, возвращается None,
и роутер отвечает обычным ботом по ключевым словам (app/bot.py).
"""

import json
import logging
import random
import re
import time
from pathlib import Path

import httpx2

from app.bot import CODE_REPLIES, JAILBREAK_REPLIES, BotReply
from app.config import settings
from app.insults import classify

logger = logging.getLogger("murtelecom.llm")

# Эффекты, которые нейросеть может включить. "hang" сюда не входит:
# зависание остаётся наказанием за грубость и включается только правилами.
EFFECTS = ("paw_rain", "wake_cat", "open_registry")
MOODS = ("calm", "mad")  # настроение Мурзи: от него зависит звук на сайте

# Образ, знания и примеры диалогов лежат в prompts/murzya.md - их можно править как обычный текст.
# Файл перечитывается, когда меняется, так что перезапускать сервер не нужно.
PROMPT_FILE = Path(__file__).resolve().parent.parent / "prompts" / "murzya.md"

# Техническая часть инструкции: от неё зависит работа сайта, поэтому она в коде, а не в файле.
TECH_PROMPT = """

# Эффекты на сайте (поле effect)

Почти всегда effect = null. Включай эффект, только если пользователь прямо об этом попросил \
или сообщение точно подходит:
- paw_rain - дождь из лапок, только если просят праздник, веселье или что-то показать;
- wake_cat - только если тебя будят или спрашивают, спишь ли ты;
- open_registry - только если спрашивают, что заблокировано, или про реестр.
Приветствие, жалоба, вопрос про тарифы или оплату - всегда effect = null. \
В тексте ответа не упоминай эффекты и не обещай их.

# Настроение (поле mood)

- mad - ты ворчишь, обиделся, недоволен или испугался: жалобы на связь, собаки, пылесос, тебя дразнят или будят;
- calm - во всех остальных случаях: помогаешь, радуешься, поддерживаешь, болтаешь.

# Формат ответа

Отвечай строго JSON-объектом: {"reply": "текст ответа", "effect": null, "mood": "calm"}."""

_prompt_cache: tuple[float, str] = (0.0, "")


def system_prompt() -> str:
    global _prompt_cache
    mtime = PROMPT_FILE.stat().st_mtime
    if mtime != _prompt_cache[0]:
        _prompt_cache = (mtime, PROMPT_FILE.read_text(encoding="utf-8").strip())
        logger.info("Инструкция Мурзи загружена из %s", PROMPT_FILE.name)
    return _prompt_cache[1] + TECH_PROMPT


RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "reply": {"type": "string"},
        "effect": {"anyOf": [{"type": "null"}, {"type": "string", "enum": list(EFFECTS)}]},
        "mood": {"type": "string", "enum": list(MOODS)},
    },
    "required": ["reply", "effect", "mood"],
}

RETRY_AFTER = 30  # секунд не беспокоить сервер после ошибки, чтобы чат не ждал таймаут каждый раз
_unavailable_until = 0.0


def build_messages(history: list[tuple[str, str]], text: str) -> list[dict[str, str]]:
    """history - пары (sender, text) из базы, от старых к новым."""
    messages = [{"role": "system", "content": system_prompt()}]
    for sender, message in history:
        messages.append({"role": "user" if sender == "user" else "assistant", "content": message})
    messages.append({"role": "user", "content": text})
    return messages


# Признаки кода в ответе: блоки ```, строки вида "def f(", "import x", "print(...)", "x = y;"
CODE_PATTERN = re.compile(
    r"```|<\?php|<script|^\s*(def|class|import|from|for|while|return|function|const|let|var|"
    r"public|#include|SELECT|print|console\.log)\b|^\s*\w+\s*=\s*.+[;)]\s*$|\{\s*$|^\s*\}\s*$",
    re.MULTILINE | re.IGNORECASE,
)


def looks_like_code(text: str) -> bool:
    return CODE_PATTERN.search(text) is not None


def _shingles(text: str, size: int = 6) -> set[tuple[str, ...]]:
    words = re.findall(r"\w+", text.lower())
    return {tuple(words[i:i + size]) for i in range(len(words) - size + 1)}


# Разделы, которые Мурзя и должен пересказывать своими словами: это не утечка
PUBLIC_SECTIONS = ("Что ты знаешь", "Что ты любишь", "Примеры диалогов")


def leaks_prompt(reply: str) -> bool:
    """Ответ пересказывает инструкцию: 2+ куска по 6 слов подряд совпадают со служебными разделами."""
    sections = PROMPT_FILE.read_text(encoding="utf-8").split("\n# ")
    private = [part for part in sections if not part.lstrip("# ").startswith(PUBLIC_SECTIONS)]
    return len(_shingles(reply) & _shingles("\n".join(private) + TECH_PROMPT)) >= 2


# Qwen иногда вставляет китайские или японские слова посреди русского текста, а ещё эмодзи
FOREIGN_SCRIPT = re.compile(r"[぀-ヿ㐀-鿿가-힯＀-￯\U0001F000-\U0001FAFF☀-➿️]+")
CAT_MARKERS = re.compile(r"\*|~|:3|>~<|мур|мяу|ня\b|котик|лап", re.IGNORECASE)
CAT_TAILS = [" *мурчит*", " Мур~", " *машет хвостиком*", " :3", " *прячет мордочку за лапкой*"]


def stay_in_character(reply: str) -> str:
    """Если модель ответила сухо, как обычный ассистент, добавляем кошачье."""
    if CAT_MARKERS.search(reply):
        return reply
    return reply + random.choice(CAT_TAILS)


NEGATED = re.compile(r"(?<!\w)не\s+\w+", re.IGNORECASE)


def parse_reply(content: str) -> BotReply | None:
    data = json.loads(content)
    reply = re.sub(r" {2,}", " ", FOREIGN_SCRIPT.sub("", str(data.get("reply", "")))).strip()
    effect = data.get("effect")
    # «ты не тупая» - утешение, поэтому слова после «не» в проверку на грубость не берём
    if not reply or len(reply) > 1000 or classify(NEGATED.sub("", reply)):
        return None
    if looks_like_code(reply):  # котик не умеет программировать, даже если модель попробовала
        logger.warning("Нейросеть попыталась написать код, ответ заменён")
        return BotReply(random.choice(CODE_REPLIES), source="rules")
    if leaks_prompt(reply):
        logger.warning("Нейросеть начала пересказывать инструкцию, ответ заменён")
        return BotReply(random.choice(JAILBREAK_REPLIES), source="rules")
    reply = stay_in_character(reply)
    mood = data.get("mood")
    return BotReply(
        reply, effect=effect if effect in EFFECTS else None, source="llm", mood=mood if mood in MOODS else "calm"
    )


async def ask_llm(history: list[tuple[str, str]], text: str) -> BotReply | None:
    global _unavailable_until
    if not settings.llm_url or time.monotonic() < _unavailable_until:
        return None

    payload = {
        "model": settings.llm_model,
        "messages": build_messages(history, text),
        "temperature": 0.8,
        "presence_penalty": 0.4,  # меньше повторов одних и тех же фраз
        "max_tokens": 300,
        "response_format": {"type": "json_object", "schema": RESPONSE_SCHEMA},
    }
    headers = {"Authorization": f"Bearer {settings.llm_api_key}"} if settings.llm_api_key else {}
    timeout = httpx2.Timeout(settings.llm_timeout, connect=3)
    started = time.monotonic()
    try:
        async with httpx2.AsyncClient(timeout=timeout) as client:
            response = await client.post(
                f"{settings.llm_url.rstrip('/')}/v1/chat/completions", json=payload, headers=headers
            )
            response.raise_for_status()
            content = response.json()["choices"][0]["message"]["content"]
    except (httpx2.HTTPError, KeyError, IndexError, TypeError, ValueError) as error:
        # сервер не отвечает или отвечает не то: пауза, чтобы следующие сообщения не ждали таймаут
        _unavailable_until = time.monotonic() + RETRY_AFTER
        logger.warning("Нейросеть недоступна (%s), отвечают правила", error.__class__.__name__)
        return None

    # сервер работает, но этот ответ плохой (например, JSON оборвался на max_tokens):
    # паузу не ставим, следующее сообщение снова пойдёт в нейросеть
    try:
        reply = parse_reply(content)
    except (ValueError, TypeError, AttributeError):
        reply = None

    logger.info("Нейросеть ответила за %.1f с", time.monotonic() - started)
    if reply is None:
        logger.warning("Ответ нейросети отброшен, отвечают правила")
    return reply
