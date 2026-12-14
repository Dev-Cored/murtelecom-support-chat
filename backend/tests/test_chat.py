from fastapi.testclient import TestClient

import pytest

from app.bot import (
    ALL_OFFENDED_REPLIES,
    COMPLAINT_REPLIES,
    DEFAULT_REPLIES,
    FORGIVE_REPLIES,
    OFFENDED_REPLIES,
    REVENGE_TEMPLATES,
    RULE_LIST,
    get_bot_reply,
)
from app.insults import classify, is_insult


def test_create_session(client: TestClient, auth_headers: dict[str, str]) -> None:
    response = client.post("/chat/session", headers=auth_headers)

    assert response.status_code == 201
    assert response.json()["id"] > 0


def test_send_message_saves_both_messages(
    client: TestClient, auth_headers: dict[str, str], session_id: int
) -> None:
    response = client.post(
        "/chat/message",
        headers=auth_headers,
        json={"session_id": session_id, "text": "Какие у вас тарифы?"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["user_message"]["sender"] == "user"
    assert body["user_message"]["text"] == "Какие у вас тарифы?"
    assert body["bot_message"]["sender"] == "bot"
    assert body["bot_message"]["text"]

    history = client.get(f"/chat/history/{session_id}", headers=auth_headers).json()
    assert [m["sender"] for m in history["messages"]] == ["user", "bot"]


def test_history_keeps_order(
    client: TestClient, auth_headers: dict[str, str], session_id: int
) -> None:
    for text in ["Привет", "Интернет тормозит", "Спасибо"]:
        client.post("/chat/message", headers=auth_headers, json={"session_id": session_id, "text": text})

    response = client.get(f"/chat/history/{session_id}", headers=auth_headers)

    assert response.status_code == 200
    messages = response.json()["messages"]
    assert len(messages) == 6
    assert [m["text"] for m in messages if m["sender"] == "user"] == ["Привет", "Интернет тормозит", "Спасибо"]


def test_empty_message_is_rejected(
    client: TestClient, auth_headers: dict[str, str], session_id: int
) -> None:
    response = client.post(
        "/chat/message", headers=auth_headers, json={"session_id": session_id, "text": "   "}
    )

    assert response.status_code == 422


def test_message_to_missing_session(client: TestClient, auth_headers: dict[str, str]) -> None:
    response = client.post("/chat/message", headers=auth_headers, json={"session_id": 999, "text": "Ау"})

    assert response.status_code == 404


def test_invalid_session_id(client: TestClient, auth_headers: dict[str, str]) -> None:
    assert client.get("/chat/history/abc", headers=auth_headers).status_code == 422
    assert client.get("/chat/history/0", headers=auth_headers).status_code == 422


def test_foreign_session_is_hidden(
    client: TestClient, session_id: int, other_headers: dict[str, str]
) -> None:
    history = client.get(f"/chat/history/{session_id}", headers=other_headers)
    message = client.post(
        "/chat/message", headers=other_headers, json={"session_id": session_id, "text": "Хи-хи"}
    )

    assert history.status_code == 403
    assert message.status_code == 403


def test_bot_answers_complaint_with_complaint_reply() -> None:
    assert get_bot_reply("Привет, интернет ТОРМОЗИТ!").text in COMPLAINT_REPLIES


def test_bot_has_default_reply() -> None:
    assert get_bot_reply("как приготовить борщ").text in DEFAULT_REPLIES


def test_insult_detection_respects_word_boundaries() -> None:
    assert is_insult("Мурзя, ты тупой")
    assert not is_insult("интернет плохо работает")  # "лох" внутри "плохо" - не оскорбление


def test_first_insult_offends_second_triggers_revenge(
    client: TestClient, auth_headers: dict[str, str], session_id: int
) -> None:
    first = client.post(
        "/chat/message", headers=auth_headers, json={"session_id": session_id, "text": "ты дурак"}
    ).json()
    assert first["bot_message"]["text"] in OFFENDED_REPLIES["insult"]
    assert first["effect"] is None

    second = client.post(
        "/chat/message", headers=auth_headers, json={"session_id": session_id, "text": "всё равно дурак"}
    ).json()
    assert second["effect"] == "hang"
    assert second["followup_message"]["text"] in FORGIVE_REPLIES
    assert "testclient" in second["bot_message"]["text"]  # адрес клиента подставлен в угрозу
    assert "кабел" in second["bot_message"]["text"]


def test_revenge_shows_joke_location_for_local_ip() -> None:
    reply = get_bot_reply("заткнись", insults_before=1, client_ip="127.0.0.1")
    assert "127.0.0.1" in reply.text
    assert "Локалхостово" in reply.text


@pytest.mark.parametrize(
    "text",
    ["ты дурак", "бесполезный кот", "заткнись", "пошёл вон", "блохастый", "чмо", "лошара", "ничтожество",
     "дуууурак", "д.у.р.а.к", "д у р а к", "дур@к", "тyп0й", "you are stupid"],
)
def test_insults_are_detected(text: str) -> None:
    assert classify(text) == "insult"


@pytest.mark.parametrize("text", ["бля", "пиздец", "заебал", "сука", "мудак", "говно", "x*й", "xyй"])
def test_swearing_is_detected(text: str) -> None:
    assert classify(text) == "swear"


@pytest.mark.parametrize("text", ["кастрирую тебя", "пущу на шаурму", "сдам в приют", "утоплю"])
def test_threats_to_cat_are_detected(text: str) -> None:
    assert classify(text) == "threat"


@pytest.mark.parametrize(
    "text",
    ["интернет плохо работает", "хлеб", "небо", "употреблять", "дураков нет", "тупое лезвие",
     "сукно", "рубля", "ребята", "привет, сколько стоит тариф?"],
)
def test_normal_words_are_not_insults(text: str) -> None:
    assert not is_insult(text)


def test_reply_matches_kind_of_rudeness() -> None:
    assert get_bot_reply("сука").text in OFFENDED_REPLIES["swear"]
    assert get_bot_reply("кастрирую").text in OFFENDED_REPLIES["threat"]
    assert get_bot_reply("дурак").text in ALL_OFFENDED_REPLIES


def test_every_topic_has_at_least_five_replies() -> None:
    groups = [replies for _, replies in RULE_LIST]
    groups += list(OFFENDED_REPLIES.values()) + [DEFAULT_REPLIES, REVENGE_TEMPLATES, FORGIVE_REPLIES]
    assert all(len(replies) >= 5 for replies in groups)


def reply_group(text: str) -> list[str]:
    reply = get_bot_reply(text).text
    for _, replies in RULE_LIST:
        if reply in replies:
            return replies
    return DEFAULT_REPLIES


@pytest.mark.parametrize(
    ("text", "keyword"),
    [
        ("Какие каналы есть в ТВ?", "каналов"),
        ("хочу симку", "Симочки"),
        ("какой у вас пинг", "Пинг"),
        ("хочу расторгнуть договор", "Расторгнуть"),
        ("переезжаю, нужен мастер", "Переезд"),
        ("верните деньги", "Перерасчёт"),
        ("как войти в личный кабинет", "кабинет"),
        ("график работы салонов", "Салоны"),
        ("есть промокод?", "Промокод"),
        ("хочешь рыбку?", "Вкусняшки"),
        ("у меня собака", "котиках"),
        ("кто ты такой", "Мурзя"),
        ("как дела?", "Поспал"),
        ("ты такой милый", "серьёзный инженер"),
        ("пока!", "Пока-пока"),
    ],
)
def test_new_topics(text: str, keyword: str) -> None:
    assert any(keyword in reply for reply in reply_group(text))


@pytest.mark.parametrize("text", ["покажи тарифы", "твой роутер", "а что по оплате"])
def test_short_keywords_do_not_hide_inside_words(text: str) -> None:
    group = reply_group(text)
    assert not any("Пока-пока" in reply for reply in group)
    assert not any("каналов" in reply for reply in group)


@pytest.mark.parametrize(
    ("text", "mood"),
    [("привет", "calm"), ("какие тарифы?", "calm"), ("интернет тормозит", "mad"), ("ты дурак", "mad"), ("собаки лучше", "mad")],
)
def test_reply_mood(text: str, mood: str, client: TestClient, auth_headers: dict[str, str], session_id: int) -> None:
    response = client.post("/chat/message", json={"session_id": session_id, "text": text}, headers=auth_headers)
    assert response.json()["mood"] == mood


def test_revenge_is_mad() -> None:
    assert get_bot_reply("ты дурак", insults_before=1).mood == "mad"
