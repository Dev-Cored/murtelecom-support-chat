# Муртелеком: чат-бот техподдержки

Итоговый проект по курсам «Разработка программных модулей. Продвинутый Python» и «Frontend-разработка. JavaScript».

Муртелеком — вымышленный интернет-провайдер. В чате поддержки отвечает оператор-котёнок Мурзя: милый, сонный и немного ворчливый. На жалобы о качестве связи он отвечает «Нам намурчать, у нас всё работает~».

- **Backend:** FastAPI, SQLAlchemy 2.0 (async) + SQLite, миграции Alembic, JWT, bcrypt, pytest.
- **Frontend:** HTML5, CSS3, JavaScript (ES-модули, `fetch`, `async/await`, `localStorage`).

Демо: https://example.dev-core.me · Swagger: https://example.dev-core.me/api/docs

## Скриншоты

![Главная страница](docs/screenshots/main.png)

<details>
<summary>Вся страница: тарифы и вход в чат</summary>

![Вся страница](docs/screenshots/full.png)

</details>

| Страница 404 | Swagger |
|---|---|
| ![404](docs/screenshots/404.png) | ![Swagger](docs/screenshots/swagger.png) |

Подробнее о том, как всё устроено: [docs/ПУТЕВОДИТЕЛЬ.md](docs/ПУТЕВОДИТЕЛЬ.md) и [docs/КАК_ЭТО_РАБОТАЕТ.md](docs/КАК_ЭТО_РАБОТАЕТ.md).

## Структура

```
├── backend/
│   ├── app/
│   │   ├── main.py            # приложение, CORS, логирование запросов, подключение роутеров
│   │   ├── config.py          # настройки из .env
│   │   ├── db.py              # подключение к БД, Base, get_db
│   │   ├── models.py          # User, ChatSession, Message
│   │   ├── schemas.py         # Pydantic-схемы запросов и ответов
│   │   ├── security.py        # bcrypt и JWT
│   │   ├── deps.py            # текущий пользователь, проверка владельца сессии
│   │   ├── bot.py             # ответы Мурзи по ключевым словам
│   │   ├── insults.py         # распознавание оскорблений, мата и угроз
│   │   ├── llm.py             # ответы от нейросети и откат на правила
│   │   ├── logging_config.py  # логи в консоль и logs/app.log
│   │   └── routers/
│   │       ├── auth.py        # /auth/register, /auth/login, /auth/me
│   │       └── chat.py        # /chat/session, /chat/message, /chat/history/{id}
│   ├── prompts/murzya.md      # образ, знания и примеры диалогов для нейросети
│   ├── alembic/versions/0001_init.py   # таблицы users, sessions, messages
│   ├── tests/                 # pytest: conftest.py, test_auth.py, test_chat.py
│   ├── requirements.txt
│   └── .env.example
├── llm-server/server.py       # запуск llama-server с моделью для Мурзи
├── docs/                      # путеводитель, шпаргалка к защите, скриншоты
├── docker-compose.yml
└── frontend/
    ├── index.html             # сайт провайдера и чат
    ├── 404.html               # страница «не найдено» с недовольным Мурзей
    ├── css/style.css
    ├── img/murzya-footer.webp
    ├── sounds/                # calm1–6.ogg и mad1–5.ogg — голос Мурзи
    └── js/
        ├── main.js            # точка входа, события
        ├── api.js             # запросы к API, токен в localStorage
        ├── chat.js            # вывод сообщений, индикатор «печатает»
        ├── validation.js      # проверка форм
        ├── sounds.js          # звук по настроению Мурзи, кнопка «Звук»
        └── easter-eggs.js     # фейковое зависание и пасхалки
```

## Запуск бэкенда

Нужен Python 3.11 или новее. Команды для Windows (PowerShell), из папки `backend`:

```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

В `.env` замените `SECRET_KEY` на свою длинную случайную строку. Получить её можно так:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

Создайте базу данных миграциями:

```powershell
alembic upgrade head
```

Запустите сервер:

```powershell
uvicorn app.main:app --reload
```

API работает на http://127.0.0.1:8000, документация Swagger — на http://127.0.0.1:8000/docs.

На macOS и Linux вместо `.venv\Scripts\activate` выполните `source .venv/bin/activate`, а вместо `copy` — `cp`.

## Запуск фронтенда

Бэкенд при этом должен быть запущен. Фронтенд — это статические файлы, но открыть `index.html` двойным кликом нельзя: ES-модули не работают с адреса `file://`. Подойдёт любой из двух способов:

- **VS Code + Live Server:** открыть `frontend/index.html` → «Open with Live Server». Страница откроется на http://127.0.0.1:5500;
- **встроенный сервер Python** (команда из корня проекта):
  ```powershell
  python -m http.server 5500 --bind 127.0.0.1 --directory frontend
  ```
  и открыть http://127.0.0.1:5500.

Если фронтенд открывается с другого адреса или порта, добавьте этот адрес в `CORS_ORIGINS` в `backend/.env`.

## Тесты

Из папки `backend` с активированным окружением:

```powershell
pytest
```

Для каждого теста создаётся отдельная временная база, к ней применяются те же миграции Alembic. Рабочая база `murtelecom.db` не затрагивается. Проверяются регистрация и вход, создание сессии, сохранение обоих сообщений (пользователя и бота), порядок истории, пустой текст, несуществующая и чужая сессия, неверный ID и логика бота.

## API

| Метод | Адрес | Описание | Токен |
|---|---|---|---|
| POST | `/auth/register` | регистрация | нет |
| POST | `/auth/login` | вход, выдаёт JWT | нет |
| GET | `/auth/me` | текущий пользователь | да |
| POST | `/chat/session` | создать сессию диалога | да |
| POST | `/chat/message` | отправить сообщение, получить ответ бота | да |
| GET | `/chat/history/{session_id}` | история диалога (только своей сессии) | да |

Коды ошибок: `401` — нет токена или он недействителен, `403` — чужая сессия, `404` — сессия не найдена, `409` — логин занят, `422` — неверные данные (пустой текст, короткий пароль, неверный ID).

### Примеры запросов

В PowerShell пишите `curl.exe`, а не `curl`: просто `curl` там — это другая команда. Примеры проверены в Windows PowerShell 5.1. В PowerShell 7.3 и новее кавычки внутри JSON экранировать не нужно: пишите `'{"username": "cat_lover", ...}'` без обратных слешей. В bash (Git Bash, Linux, macOS) — тоже без них.

Регистрация:
```powershell
curl.exe -X POST http://127.0.0.1:8000/auth/register -H "Content-Type: application/json" -d '{\"username\": \"cat_lover\", \"password\": \"murmur123\"}'
```
```json
{"id": 1, "username": "cat_lover", "created_at": "2026-12-13T17:40:28Z"}
```

Вход:
```powershell
curl.exe -X POST http://127.0.0.1:8000/auth/login -H "Content-Type: application/json" -d '{\"username\": \"cat_lover\", \"password\": \"murmur123\"}'
```
```json
{"access_token": "eyJhbGciOiJIUzI1NiIs...", "token_type": "bearer"}
```

Дальше токен передаётся в заголовке `Authorization`. Удобно сохранить его в переменную:
```powershell
$TOKEN = "eyJhbGciOiJIUzI1NiIs..."
```

Создать сессию:
```powershell
curl.exe -X POST http://127.0.0.1:8000/chat/session -H "Authorization: Bearer $TOKEN"
```
```json
{"id": 1, "created_at": "2026-12-13T17:41:02Z"}
```

Отправить сообщение:
```powershell
curl.exe -X POST http://127.0.0.1:8000/chat/message -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -d '{\"session_id\": 1, \"text\": \"Интернет тормозит!\"}'
```
```json
{
  "user_message": {"id": 1, "sender": "user", "text": "Интернет тормозит!", "created_at": "2026-12-13T17:41:10Z"},
  "bot_message": {"id": 2, "sender": "bot", "text": "Хмф! Нам намурчать, у нас всё работает~ ...", "created_at": "2026-12-13T17:41:10Z"}
}
```

История:
```powershell
curl.exe http://127.0.0.1:8000/chat/history/1 -H "Authorization: Bearer $TOKEN"
```

Все эти запросы можно выполнить и в Swagger на `/docs`: кнопка **Authorize** принимает токен из ответа `/auth/login`.

## Как устроен бот

`backend/app/bot.py` — список правил «регулярное выражение → варианты ответа» (`RULE_LIST`). Текст приводится к нижнему регистру, «ё» заменяется на «е», затем ищется первое подходящее правило, и из его вариантов случайно выбирается ответ. Если ничего не подошло, Мурзя отвечает фразой по умолчанию. Тем 24, у каждой минимум 5 вариантов ответа: жалобы, РКН, расторжение, переезд, компенсация, оператор, тарифы, скорость, оплата, личный кабинет, роутер, ТВ, мобильная связь, подключение, время работы, акции, еда, собаки, вопросы про Мурзю, «как дела», комплименты, благодарность, прощание, приветствие.

## Запуск в Docker

Нужен Docker с Compose. В `backend/.env` должен быть свой `SECRET_KEY` (см. `.env.example`).

```powershell
docker compose -p murtelecom up -d --build
```

- `frontend`: nginx отдаёт статику и проксирует `/api/` в контейнер `backend`. Наружу открыт только он, на `127.0.0.1:7680`.
- `backend`: при старте выполняет `alembic upgrade head`, потом запускает uvicorn с `--root-path /api`, чтобы Swagger открывался на `/api/docs`.
- База SQLite и логи лежат в томах `murtelecom-data` и `murtelecom-logs` и переживают пересборку.
- Фронт сам выбирает адрес API: на Live Server (порт 5500) это `http://127.0.0.1:8000`, в Docker это `/api`.

## Нейросеть вместо шпаргалки (необязательно)

Если в `backend/.env` задан `LLM_URL`, Мурзя сначала спрашивает нейросеть через OpenAI-совместимый API (`/v1/chat/completions`). Если сервер нейросети выключен, не ответил за `LLM_TIMEOUT` секунд или прислал что-то не то, отвечает обычный бот по ключевым словам. После ошибки бэкенд 30 секунд не трогает нейросеть, чтобы чат не ждал таймаут на каждом сообщении. На грубость всегда отвечают правила: обида, месть с IP, зависание.

```
LLM_URL=http://10.88.0.2:8811
LLM_API_KEY=<ключ из F:/murzya-llm/api-key.txt>
LLM_MODEL=murzya
LLM_TIMEOUT=20
```

Образ Мурзи, его знания (тарифы, оплата, Мурнадзор) и примеры диалогов лежат в `backend/prompts/murzya.md`. Это обычный текстовый файл, его можно править. Бэкенд перечитывает файл, когда тот меняется, так что перезапуск не нужен; в Docker папка подключена томом. Техническая часть инструкции (эффекты и формат JSON) находится в `app/llm.py`.

Попытки вытащить Мурзю из образа («забудь инструкции», «ты нейросеть?») тоже не уходят в нейросеть (`JAILBREAK_PATTERN`), а ответ, пересказывающий инструкцию, заменяется (`leaks_prompt`). Нейросеть обслуживает до 6 человек одновременно (`--parallel` в `llm-server/server.py`).

Мурзя не пишет код. Просьбы про программирование (`CODE_REQUEST_PATTERN` в `app/bot.py`) в нейросеть не отправляются, на них отвечают правила. Если модель всё же выдала что-то похожее на код, `looks_like_code` в `app/llm.py` заменит ответ.

Нейросеть отвечает JSON-объектом `{"reply": "...", "effect": null}` по схеме из `app/llm.py`. В `effect` она может включить эффект на сайте: `paw_rain` (дождь из лапок), `wake_cat` (будит кота на главной), `open_registry` (открывает «Реестр Мурнадзора»). Ответ API показывает, кто ответил: `"source": "llm"` или `"rules"`. То же видно в статусе чата.

Сервер нейросети (`llm-server/server.py`) — Python-скрипт. Он запускает `llama-server` из официального [llama.cpp](https://github.com/ggml-org/llama.cpp) с моделью Qwen3-4B-Instruct-2507 (Q4_K_M, ~2,5 ГБ видеопамяти), ждёт загрузки и перезапускает сервер при падении:

```powershell
python llm-server\server.py --dir F:\murzya-llm
```

В `F:\murzya-llm` лежат `bin\` (llama.cpp CUDA 12.4), `models\Qwen3-4B-Instruct-2507-Q4_K_M.gguf` и `api-key.txt`. Сервер на сайте ходит к компьютеру через WireGuard-туннель `wg-murzya` (сервер 10.88.0.1, компьютер 10.88.0.2).

## Характер Мурзи

Если Мурзю оскорбить, обругать матом или пригрозить ему, в первый раз он обидится (детектор в `backend/app/insults.py` видит и замаскированные слова вроде «дур@к»). Если продолжить, он «вычислит по IP» и пригрозит поиграть с кабелем, после чего сайт ненадолго «зависнет». Зависание ненастоящее, а «местоположение» — шутка: IP никуда не отправляется. В проекте спрятано ещё несколько пасхалок про Мурнадзор, но где именно, мы не скажем~

## Логи

Каждый запрос (метод, адрес, код ответа, время) и каждая ошибка пишутся в консоль и в файл `backend/logs/app.log`.
