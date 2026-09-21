from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse

from mesto_est.api import router
from mesto_est.checkin.routes import AttemptLimiter
from mesto_est.checkin.routes import router as checkin_router
from mesto_est.coordinator import router as coordinator_router
from mesto_est.db import Database
from mesto_est.errors import RequestContextMiddleware, error_response
from mesto_est.integrations.max.webhook import router as max_router
from mesto_est.logging import configure_logging, log_event, request_id
from mesto_est.migrations import expected_heads
from mesto_est.miniapp import router as miniapp_router
from mesto_est.openapi import install_contract
from mesto_est.participation.contracts import DomainError
from mesto_est.participation.routes import router as participation_router
from mesto_est.settings import Settings


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        database = Database(settings)
        app.state.database = database
        app.state.settings = settings
        try:
            app.state.expected_heads = expected_heads()
            log_event("application_started")
            yield
        finally:
            await database.close()
            log_event("application_stopped")

    app = FastAPI(title="Место есть", version="0.1.0", lifespan=lifespan, debug=False)
    app.add_middleware(RequestContextMiddleware)
    app.include_router(router)
    app.include_router(participation_router)
    app.include_router(max_router)
    app.include_router(miniapp_router)
    app.include_router(checkin_router)
    app.include_router(coordinator_router)
    app.state.checkin_limiter = AttemptLimiter()
    from pathlib import Path

    from starlette.staticfiles import StaticFiles

    frontend_dist = Path(__file__).resolve().parents[3] / "frontend" / "dist"
    if frontend_dist.is_dir():
        app.mount("/miniapp", StaticFiles(directory=frontend_dist, html=True), name="miniapp")

    @app.exception_handler(DomainError)
    async def domain_error(request: Request, exc: DomainError):
        messages = {
            "AUTHENTICATION_REQUIRED": "Требуется подтверждённая авторизация.",
            "AUTH_INVALID": "Не удалось подтвердить вход. Откройте приложение заново из MAX.",
            "AUTH_EXPIRED": "Время входа истекло. Откройте приложение заново из MAX.",
            "NOT_FOUND": "Объект не найден.",
            "FORBIDDEN": "Недостаточно прав.",
            "SESSION_CLOSED": "Участие в этом занятии закрыто.",
            "INVALID_SESSION_TIME": "Начало должно быть в будущем, окончание — после начала.",
            "WAITLIST_DISABLED": "Очередь отключена.",
            "WAITLIST_ACTIVE": "У вас уже есть активная запись в очереди.",
            "NO_CAPACITY": "Свободных мест нет.",
            "OFFER_EXPIRED": "Время подтверждения закончилось.",
            "OFFER_NOT_ACTIVE": "Предложение больше не активно.",
            "IDEMPOTENCY_CONFLICT": "Ключ команды уже использован для другого действия.",
            "ALREADY_CHECKED_IN": "Посещение уже отмечено.",
            "PASS_NOT_FOUND": "Пропуск не найден. Проверьте код.",
            "PASS_WRONG_SESSION": "Этот пропуск относится к другому занятию.",
            "PASS_INVALID": "Пропуск недействителен. Проверьте состояние записи и занятия.",
            "INVALID_PASS_INPUT": "Укажите QR-код или короткий код пропуска.",
            "PASS_ISSUANCE_FAILED": "Не удалось выдать пропуск. Попробуйте ещё раз.",
            "CHECKIN_RATE_LIMIT": "Слишком много попыток. Подождите минуту.",
        }
        return JSONResponse(
            {
                "error": {
                    "code": exc.code,
                    "message": messages.get(exc.code, "Операция не выполнена."),
                },
                "request_id": request_id.get(),
            },
            status_code=exc.http_status,
        )

    @app.exception_handler(SQLAlchemyError)
    async def database_error(request: Request, exc: SQLAlchemyError):
        return error_response(503, "DATABASE_OPERATION_FAILED")

    @app.exception_handler(OSError)
    @app.exception_handler(TimeoutError)
    async def backend_unavailable(request: Request, exc: Exception):
        # asyncpg connect/refusal/deadline failures can escape SQLAlchemy wrapping.
        # Safe temporary-unavailability classification, never expose driver details.
        return error_response(503, "BACKEND_UNAVAILABLE")

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException):
        return error_response(
            exc.status_code, "NOT_FOUND" if exc.status_code == 404 else "HTTP_ERROR"
        )

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, exc: RequestValidationError):
        return error_response(422, "INVALID_REQUEST")

    install_contract(app)
    return app
