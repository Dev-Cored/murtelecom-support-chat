import logging
import time
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response

from app.config import settings
from app.logging_config import setup_logging
from app.routers import auth, chat

setup_logging()
logger = logging.getLogger("murtelecom")

app = FastAPI(
    title="Муртелеком: поддержка",
    description=(
        "API чат-бота техподдержки провайдера «Муртелеком». Отвечает оператор-котик Мурзя.\n\n"
        "Как попробовать: зарегистрируйтесь в `/auth/register`, получите токен в `/auth/login`, "
        "нажмите **Authorize** и вставьте токен. Затем создайте сессию и пишите в `/chat/message`."
    ),
    version="1.0.0",
)


@app.middleware("http")
async def log_requests(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    started = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        logger.exception("Ошибка при обработке %s %s", request.method, request.url.path)
        return JSONResponse(status_code=500, content={"detail": "Внутренняя ошибка сервера"})

    ms = (time.perf_counter() - started) * 1000
    level = logging.WARNING if response.status_code >= 400 else logging.INFO
    logger.log(level, "%s %s -> %s (%.0f мс)", request.method, request.url.path, response.status_code, ms)
    return response


@app.exception_handler(RequestValidationError)
async def log_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    fields = ", ".join(".".join(str(part) for part in err["loc"]) for err in exc.errors())
    logger.warning("Неверные данные в %s %s: %s", request.method, request.url.path, fields)
    return await request_validation_exception_handler(request, exc)


# CORS добавляется последним, чтобы стоять снаружи и отвечать на предварительные запросы браузера
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(chat.router)


@app.get("/", tags=["служебное"], summary="Проверка, что сервер работает")
async def root() -> dict[str, str]:
    return {"status": "ok", "message": "Мур, сервер работает"}
