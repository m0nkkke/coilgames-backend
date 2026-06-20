import logging
import uuid
from typing import Annotated

from api.dependencies.auth.user_role import require_moderator
from api.dependencies.image_upload import check_upload_permission
from api.dependencies.s3dep import S3Dependency
from core.auth.fastapi_users import current_user
from core.config import settings
from core.exceptions import BusinessValidationException, NotFoundException
from crud.image import image_crud
from db.db_helper import db_helper
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from models.image import ImageEntityType
from models.user import User
from schemas.image import ImageCreate, ImageListResponse, ImageResponse, ImageUpdate
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

router = APIRouter(prefix=settings.api.v1.images, tags=["images"])


@router.post(
    "/upload",
    response_model=ImageResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(check_upload_permission)],
    summary="Загрузить изображение с файлом",
)
async def upload_image(
    user: Annotated[User, Depends(current_user)],
    s3: S3Dependency = None,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)] = None,
    file: UploadFile = File(...),
    entity_type: ImageEntityType = Form(...),
    entity_id: int = Form(...),
    alt_text: str | None = Form(None),
    is_primary: bool = Form(False),
    weight: int = Form(0),
):
    allowed_types = {"image/jpeg", "image/png", "image/gif", "image/webp"}
    if file.content_type not in allowed_types:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Неподдерживаемый тип файла: {file.content_type}")

    file_id = str(uuid.uuid4())
    file_extension = file.filename.split(".")[-1] if "." in file.filename else "jpg"
    object_name = f"images/{entity_type.value}/{entity_id}/{file_id}.{file_extension}"

    content = await file.read()
    await s3.upload_file(content, object_name, file.content_type)

    image_data = ImageCreate(
        url=object_name,
        alt_text=alt_text or file.filename,
        entity_type=entity_type,
        entity_id=entity_id,
        is_primary=is_primary,
        weight=weight,
        uploaded_by=user.id,
    )

    image = await image_crud.create(db, image_data)

    response = ImageResponse.model_validate(image)
    response.temp_url = s3.get_public_url(object_name)
    return response


@router.post(
    "/upload-multiple",
    response_model=list[ImageResponse],
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(check_upload_permission)],
    summary="Загрузить несколько изображений",
)
async def upload_multiple_images(
    user: Annotated[User, Depends(current_user)],
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    s3: S3Dependency = None,
    files: list[UploadFile] = File(...),
    entity_type: ImageEntityType = Form(...),
    entity_id: int = Form(...),
):
    allowed_types = {"image/jpeg", "image/png", "image/gif", "image/webp"}
    existing_images = await image_crud.get_by_entity(db, entity_type, entity_id)
    has_primary = any(img.is_primary for img in existing_images)
    uploaded_images = []

    for idx, file in enumerate(files):
        if file.content_type not in allowed_types:
            continue

        file_id = str(uuid.uuid4())
        file_extension = file.filename.split(".")[-1] if "." in file.filename else "jpg"
        object_name = f"images/{entity_type.value}/{entity_id}/{file_id}.{file_extension}"

        content = await file.read()
        await s3.upload_file(content, object_name, file.content_type)

        image_data = ImageCreate(
            url=object_name,
            alt_text=file.filename,
            entity_type=entity_type,
            entity_id=entity_id,
            is_primary=(idx == 0 and not has_primary),
            weight=len(existing_images) + idx,
            uploaded_by=user.id,
        )
        image = await image_crud.create(db, image_data)
        uploaded_images.append(image)

    if not uploaded_images:
        raise BusinessValidationException("Не удалось загрузить ни одного изображения")

    return uploaded_images


@router.get("/{image_id}/url", response_model=dict, summary="Получить URL изображения")
async def get_image_url(
    image_id: int,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)] = None,
    s3: S3Dependency = None,
):
    image = await image_crud.get(db, image_id)
    if not image:
        raise NotFoundException(f"Изображение с ID {image_id} не найдено")

    return {
        "image_id": image_id,
        "url": s3.get_public_url(image.url),
    }


@router.get("/entity/{entity_type}/{entity_id}/urls", response_model=list[dict], summary="Получить URL всех изображений сущности")
async def get_entity_images_urls(
    entity_type: ImageEntityType,
    entity_id: int,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)] = None,
    s3: S3Dependency = None,
):
    images = await image_crud.get_by_entity(db, entity_type, entity_id)
    return [
        {
            "image_id": image.id,
            "url": s3.get_public_url(image.url),
            "alt_text": image.alt_text,
            "is_primary": image.is_primary,
            "weight": image.weight,
        }
        for image in images
    ]


@router.get("/", response_model=ImageListResponse, summary="Получить список изображений")
async def get_images(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    entity_type: ImageEntityType | None = Query(None, description="Фильтр по типу сущности"),
):
    """Получить список изображений с пагинацией"""
    images, total = await image_crud.get_all(db, skip, limit, entity_type)
    return ImageListResponse(images=images, total=total)


@router.get("/entity/{entity_type}/{entity_id}", response_model=list[ImageResponse], summary="Получить изображения сущности")
async def get_images_by_entity(
    entity_type: ImageEntityType,
    entity_id: int,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
):
    """Получить все изображения конкретной сущности"""
    images = await image_crud.get_by_entity(db, entity_type, entity_id)
    return images


@router.get("/entity/{entity_type}/{entity_id}/primary", response_model=ImageResponse, summary="Получить главное изображение")
async def get_primary_image(
    entity_type: ImageEntityType,
    entity_id: int,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
):
    """Получить главное изображение сущности"""
    image = await image_crud.get_primary_image(db, entity_type, entity_id)
    if not image:
        raise NotFoundException(f"Главное изображение для {entity_type} с ID {entity_id} не найдено")
    return image


@router.get("/{image_id}", response_model=ImageResponse, summary="Получить изображение")
async def get_image(
    image_id: int,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
):
    """Получить изображение по ID"""
    image = await image_crud.get(db, image_id)
    if not image:
        raise NotFoundException(f"Изображение с ID {image_id} не найдено")
    return image


@router.put(
    "/{image_id}", response_model=ImageResponse, dependencies=[Depends(check_upload_permission)], summary="Обновить изображение"
)
async def update_image(
    image_id: int,
    data: ImageUpdate,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
):
    """Обновить изображение"""
    return await image_crud.update(db, image_id, data)


@router.patch(
    "/{image_id}/set-primary",
    dependencies=[Depends(require_moderator)],
    response_model=ImageResponse,
    summary="Установить как главное",
)
async def set_primary_image(
    image_id: int,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
):
    """Установить изображение как главное для его сущности"""
    return await image_crud.set_primary(db, image_id)


@router.post(
    "/reorder",
    response_model=list[ImageResponse],
    dependencies=[Depends(require_moderator)],
    summary="Изменить порядок изображений",
)
async def reorder_images(
    image_weights: list[dict],  # [{"image_id": 1, "weight": 0}, ...]
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
):
    """
    Изменить порядок изображений

    Пример запроса:
    ```json
    [
        {"image_id": 1, "weight": 0},
        {"image_id": 2, "weight": 1},
        {"image_id": 3, "weight": 2}
    ]
    ```
    """
    image_ids_with_weights = [(item["image_id"], item["weight"]) for item in image_weights]
    images = await image_crud.reorder(db, image_ids_with_weights)
    return images


@router.delete(
    "/{image_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_moderator)],
    summary="Удалить изображение",
)
async def delete_image(
    image_id: int,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)] = None,
    s3: S3Dependency = None,
):
    """
    Удалить изображение из БД и S3
    """
    # Получаем изображение для удаления файла из S3
    image = await image_crud.get(db, image_id)
    if not image:
        raise NotFoundException(f"Изображение с ID {image_id} не найдено")

    # Удаляем файл из S3, если это путь в S3 (не внешний URL)
    if not image.url.startswith(("http://", "https://")):
        try:
            await s3.delete_file(image.url)
        except Exception as e:
            logger.warning("Не удалось удалить файл из S3 '%s': %s", image.url, e)

    await image_crud.delete(db, image_id)
    return None


@router.delete(
    "/entity/{entity_type}/{entity_id}",
    response_model=dict,
    dependencies=[Depends(require_moderator)],
    summary="Удалить все изображения сущности",
)
async def delete_images_by_entity(
    entity_type: ImageEntityType,
    entity_id: int,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)] = None,
    s3: S3Dependency = None,
):
    """
    Удалить все изображения конкретной сущности из БД и S3
    """
    # Получаем все изображения для удаления файлов из S3
    images = await image_crud.get_by_entity(db, entity_type, entity_id)

    # Удаляем файлы из S3
    deleted_from_s3 = 0
    for image in images:
        if not image.url.startswith("http://") and not image.url.startswith("https://"):
            try:
                await s3.delete_file(image.url)
                deleted_from_s3 += 1
            except Exception as e:
                logger.warning("Не удалось удалить файл из S3 '%s': %s", image.url, e)

    # Удаляем из БД
    deleted_count = await image_crud.delete_by_entity(db, entity_type, entity_id)

    return {"deleted_count": deleted_count, "deleted_from_s3": deleted_from_s3}
