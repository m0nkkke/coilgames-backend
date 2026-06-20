import logging

import uvicorn
from admin.setup import setup_admin
from ai.model_manager import model_provider
from api import router as api_router
from api.dependencies.s3dep import init_s3_bucket
from core.config import settings
from core.exceptions import AppException
from core.logging_config import setup_logging
from db import db_helper, redis_helper
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.sessions import SessionMiddleware

logger = logging.getLogger(__name__)


async def lifespan(app: FastAPI):
    # startup

    # first startup
    setup_logging()
    logger.info("Application starting...")
    # await create_superuser()
    await init_s3_bucket()
    redis_helper.create_pool()
    ai_ok = await model_provider.health_check()
    if ai_ok:
        logger.info("AI provider ready (provider=%s, model=%s)", settings.ai.provider, model_provider.model_name)
    else:
        logger.warning(
            "AI provider health check failed (provider=%s). Chat endpoints will return errors until the service is available.",
            settings.ai.provider,
        )
    logger.info("Application started successfully")
    yield
    # shutdown
    logger.info("Application shutting down...")
    await redis_helper.close()
    await db_helper.dispose()
    logger.info("Application shutdown")


main_app = FastAPI(
    lifespan=lifespan,
)

main_app.add_middleware(SessionMiddleware, secret_key=settings.admin.secret_key)

# CORS
main_app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@main_app.exception_handler(AppException)
async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
    logger.warning("Business exception: %s | path=%s | message=%s", exc.error_code, request.url.path, exc.message)
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error_code": exc.error_code,
            "message": exc.message,
        },
    )


@main_app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    errors = []
    for error in exc.errors():
        if "ctx" in error and isinstance(error.get("ctx"), dict):
            error["ctx"] = {k: str(v) if isinstance(v, Exception) else v for k, v in error["ctx"].items()}
        errors.append(error)

    logger.warning("Validation error | path=%s | errors=%s", request.url.path, errors)
    return JSONResponse(
        status_code=422,
        content={
            "error_code": "validation_error",
            "message": "Ошибка валидации запроса",
            "details": errors,
        },
    )


main_app.include_router(api_router, prefix=settings.api.prefix)

setup_admin(main_app)

if __name__ == "__main__":
    uvicorn.run(app="main:main_app", host=settings.run.host, port=settings.run.port, reload=True)
