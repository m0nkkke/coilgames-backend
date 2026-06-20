import logging
import uuid
from typing import Annotated

from api.dependencies.auth.user_role import require_admin, require_moderator
from api.dependencies.cache import GameCacheDep
from api.dependencies.s3dep import S3Dependency
from core.config import settings
from core.exceptions import BusinessValidationException, NotFoundException
from crud.games.game_file import game_file_crud
from db.db_helper import db_helper
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import RedirectResponse
from schemas.games.game_file import (
    GameFileCreate,
    GameFileDownloadResponse,
    GameFileListResponse,
    GameFileResponse,
    GameFileUpdate,
)
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

router = APIRouter(prefix=f"{settings.api.v1.games}/files", tags=["game-files"])


@router.post(
    "/upload",
    response_model=GameFileResponse,
    # dependencies=[Depends(require_moderator)],
    status_code=status.HTTP_201_CREATED,
    summary="Загрузить файл игры",
)
async def upload_game_file(
    cache: GameCacheDep,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)] = None,
    s3: S3Dependency = None,
    file: UploadFile = File(..., description="PDF файл"),
    game_id: int = Form(..., description="ID игры"),
    file_type: str = Form(..., description="Тип файла"),
    custom_filename: str | None = Form(None, description="Пользовательское имя файла"),
):
    """
    Загрузить PDF файл игры в S3

    Поддерживаемые форматы: PDF
    """
    # Валидация типа файла
    if file.content_type != "application/pdf":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=f"Только PDF файлы разрешены. Получен: {file.content_type}"
        )

    # Проверка размера файла (например, максимум 50MB)
    content = await file.read()
    file_size = len(content)
    max_size = 50 * 1024 * 1024  # 50MB

    if file_size > max_size:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Файл слишком большой. Максимум: 50MB, получено: {file_size / 1024 / 1024:.2f}MB",
        )

    # Генерируем уникальное имя файла
    file_id = str(uuid.uuid4())
    s3_path = f"game-files/{game_id}/{file_type}/{file_id}.pdf"

    # Загружаем файл в S3
    await s3.upload_file(content, s3_path, file.content_type)

    # Определяем имя файла
    display_filename = custom_filename or file.filename

    # Создаем запись в БД
    file_data = GameFileCreate(
        game_id=game_id,
        file_type=file_type,
        filename=display_filename,
        original_filename=file.filename,
        s3_path=s3_path,
        mime_type=file.content_type,
        file_size=file_size,
    )

    game_file = await game_file_crud.create(db, file_data)
    await cache.invalidate_game_ai_cache(game_id)

    # Добавляем временный URL
    game_file.temp_url = s3.get_public_url(s3_path)

    return game_file


@router.post(
    "/upload-multiple",
    response_model=list[GameFileResponse],
    dependencies=[Depends(require_moderator)],
    status_code=status.HTTP_201_CREATED,
    summary="Загрузить несколько файлов",
)
async def upload_multiple_game_files(
    files: list[UploadFile] = File(..., description="PDF файлы"),
    game_id: int = Form(...),
    file_type: str = Form(...),
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)] = None,
    s3: S3Dependency = None,
):
    """Загрузить несколько PDF файлов одновременно"""
    uploaded_files = []
    max_size = 50 * 1024 * 1024  # 50MB

    for file in files:
        if file.content_type != "application/pdf":
            continue  # Пропускаем не-PDF файлы

        content = await file.read()
        file_size = len(content)

        if file_size > max_size:
            continue  # Пропускаем слишком большие файлы

        # Генерируем путь в S3
        file_id = str(uuid.uuid4())
        s3_path = f"game-files/{game_id}/{file_type}/{file_id}.pdf"

        # Загружаем в S3
        await s3.upload_file(content, s3_path, file.content_type)

        # Создаем запись в БД
        file_data = GameFileCreate(
            game_id=game_id,
            file_type=file_type,
            filename=file.filename,
            original_filename=file.filename,
            s3_path=s3_path,
            mime_type=file.content_type,
            file_size=file_size,
        )

        game_file = await game_file_crud.create(db, file_data)
        game_file.temp_url = s3.get_public_url(s3_path)
        uploaded_files.append(game_file)

    if not uploaded_files:
        raise BusinessValidationException("Не удалось загрузить ни одного файла")

    return uploaded_files


@router.get("/", response_model=GameFileListResponse, summary="Получить список файлов")
async def get_game_files(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    file_type: str | None = Query(None, description="Фильтр по типу файла"),
):
    """Получить список всех файлов с пагинацией"""
    files, total = await game_file_crud.get_all(db, skip, limit, file_type)
    return GameFileListResponse(files=files, total=total)


@router.get("/game/{game_id}", response_model=list[GameFileResponse], summary="Получить файлы игры")
async def get_files_by_game(
    game_id: int,
    file_type: str | None = Query(None, description="Фильтр по типу"),
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)] = None,
):
    """Получить все файлы конкретной игры"""
    files = await game_file_crud.get_by_game(db, game_id, file_type)
    return files


@router.get("/game/{game_id}/with-urls", response_model=list[GameFileResponse], summary="Получить файлы игры с URL")
async def get_files_by_game_with_urls(
    game_id: int,
    file_type: str | None = Query(None),
    expires_in: int = Query(3600, ge=300, le=7 * 24 * 3600),
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)] = None,
    s3: S3Dependency = None,
):
    """Получить все файлы игры с временными URL для скачивания"""
    files = await game_file_crud.get_by_game(db, game_id, file_type)

    # Добавляем временные URL
    for file in files:
        file.temp_url = s3.get_public_url(file.s3_path)

    return files


@router.get("/{file_id}", response_model=GameFileResponse, summary="Получить файл по ID")
async def get_game_file(
    file_id: int,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
):
    """Получить файл по ID"""
    game_file = await game_file_crud.get(db, file_id)
    if not game_file:
        raise NotFoundException(f"Файл с ID {file_id} не найден")
    return game_file


@router.get("/{file_id}/download", response_model=GameFileDownloadResponse, summary="Получить URL для скачивания")
async def get_download_url(
    file_id: int,
    expires_in: int = Query(3600, ge=300, le=7 * 24 * 3600),
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)] = None,
    s3: S3Dependency = None,
):
    """Получить временный URL для скачивания файла"""
    game_file = await game_file_crud.get(db, file_id)
    if not game_file:
        raise NotFoundException(f"Файл с ID {file_id} не найден")

    url = s3.get_public_url(game_file.s3_path)

    return GameFileDownloadResponse(
        file_id=game_file.file_id,
        filename=game_file.filename,
        url=url,
        expires_in=0,
        file_size=game_file.file_size,
        mime_type=game_file.mime_type,
    )


@router.get("/{file_id}/redirect", summary="Прямой редирект на файл")
async def redirect_to_file(
    file_id: int,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)] = None,
    s3: S3Dependency = None,
):
    """Прямой редирект на файл для скачивания"""
    game_file = await game_file_crud.get(db, file_id)
    if not game_file:
        raise NotFoundException(f"Файл с ID {file_id} не найден")

    url = s3.get_public_url(game_file.s3_path)
    return RedirectResponse(url=url)


@router.put(
    "/{file_id}", response_model=GameFileResponse, dependencies=[Depends(require_moderator)], summary="Обновить метаданные файла"
)
async def update_game_file(
    file_id: int,
    data: GameFileUpdate,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
):
    """Обновить метаданные файла (не сам файл)"""
    return await game_file_crud.update(db, file_id, data)


@router.delete(
    "/{file_id}", dependencies=[Depends(require_moderator)], status_code=status.HTTP_204_NO_CONTENT, summary="Удалить файл"
)
async def delete_game_file(
    file_id: int,
    cache: GameCacheDep,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)] = None,
    s3: S3Dependency = None,
):
    """Удалить файл из БД и S3"""
    game_file = await game_file_crud.get(db, file_id)
    if not game_file:
        raise NotFoundException(f"Файл с ID {file_id} не найден")

    try:
        await s3.delete_file(game_file.s3_path)
    except Exception as e:
        logger.warning("Не удалось удалить файл из S3 '%s': %s", game_file.s3_path, e)

    await game_file_crud.delete(db, file_id)
    await cache.invalidate_game_ai_cache(game_file.game_id)
    return None


@router.delete(
    "/game/{game_id}", response_model=dict, dependencies=[Depends(require_moderator)], summary="Удалить все файлы игры"
)
async def delete_files_by_game(
    game_id: int,
    cache: GameCacheDep,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)] = None,
    s3: S3Dependency = None,
):
    """Удалить все файлы игры из БД и S3"""
    files = await game_file_crud.get_by_game(db, game_id)

    # Удаляем файлы из S3
    deleted_from_s3 = 0
    for file in files:
        try:
            await s3.delete_file(file.s3_path)
            deleted_from_s3 += 1
        except Exception as e:
            logger.warning("Не удалось удалить файл из S3 '%s': %s", file.s3_path, e)

    # Удаляем из БД
    deleted_count = await game_file_crud.delete_by_game(db, game_id)
    await cache.invalidate_game_ai_cache(game_id)

    return {"deleted_count": deleted_count, "deleted_from_s3": deleted_from_s3}


@router.get("/game/{game_id}/stats", dependencies=[Depends(require_admin)], response_model=dict, summary="Статистика файлов игры")
async def get_game_files_stats(
    game_id: int,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
):
    """Получить статистику по файлам игры"""
    files = await game_file_crud.get_by_game(db, game_id)
    total_size = await game_file_crud.get_total_size_by_game(db, game_id)

    # Группируем по типам
    by_type = {}
    for file in files:
        file_type = file.file_type
        if file_type not in by_type:
            by_type[file_type] = {"count": 0, "total_size": 0}
        by_type[file_type]["count"] += 1
        by_type[file_type]["total_size"] += file.file_size

    return {
        "game_id": game_id,
        "total_files": len(files),
        "total_size_bytes": total_size,
        "total_size_mb": round(total_size / 1024 / 1024, 2),
        "by_type": by_type,
    }
