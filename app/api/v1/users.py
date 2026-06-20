import uuid
from typing import Annotated

from api.dependencies.s3dep import S3Dependency
from core.auth.fastapi_users import current_user, fastapi_users
from core.config import settings
from core.exceptions import NotFoundException
from crud.image import image_crud
from db.db_helper import db_helper
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from models.image import ImageEntityType
from models.user import User
from schemas.image import ImageCreate, ImageResponse
from schemas.order import LevelInfoResponse
from schemas.user import UserRead, UserUpdate
from services.level_service import level_service
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(
    prefix=settings.api.v1.users,
    tags=["users"],
)

# /me
# /{id}
router.include_router(
    router=fastapi_users.get_users_router(UserRead, UserUpdate),
)


@router.get("/me/level-info", response_model=LevelInfoResponse, summary="Информация об уровне и скидке")
async def get_level_info(
    user: Annotated[User, Depends(current_user)],
):
    """
    Получить информацию об уровне пользователя:
    - текущий уровень и XP
    - градация и процент скидки
    - доступна ли скидка в этом месяце
    - следующая градация и сколько уровней до неё
    """
    info = level_service.get_level_info(user)
    return LevelInfoResponse(**info)


@router.post(
    "/me/avatar",
    response_model=ImageResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Загрузить аватар пользователя",
)
async def upload_avatar(
    file: UploadFile = File(...),
    user: Annotated[User, Depends(current_user)] = None,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)] = None,
    s3: S3Dependency = None,
):
    allowed_types = {"image/jpeg", "image/png", "image/gif", "image/webp"}
    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Неподдерживаемый тип файла: {file.content_type}",
        )

    # Удалить старый аватар если есть
    existing = await image_crud.get_by_entity(db, ImageEntityType.user, user.id)
    for old_image in existing:
        await s3.delete_file(old_image.url)
        await image_crud.delete(db, old_image.id)

    # Загрузить новый
    file_id = str(uuid.uuid4())
    file_extension = file.filename.split(".")[-1] if "." in file.filename else "jpg"
    object_name = f"images/user/{user.id}/{file_id}.{file_extension}"

    content = await file.read()
    await s3.upload_file(content, object_name, file.content_type)

    image = await image_crud.create(
        db,
        ImageCreate(
            url=object_name,
            alt_text=f"Аватар {user.display_name}",
            entity_type=ImageEntityType.user,
            entity_id=user.id,
            is_primary=True,
            weight=0,
        ),
    )

    # Обновить поле image у пользователя
    user.image = s3.get_public_url(object_name)
    await db.commit()

    response = ImageResponse.model_validate(image)
    response.temp_url = s3.get_public_url(object_name)
    return response


@router.delete(
    "/me/avatar",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Удалить аватар пользователя",
)
async def delete_avatar(
    user: Annotated[User, Depends(current_user)],
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    s3: S3Dependency,
):
    existing = await image_crud.get_by_entity(db, ImageEntityType.user, user.id)
    if not existing:
        raise NotFoundException("Аватар не найден")

    for image in existing:
        await s3.delete_file(image.url)
        await image_crud.delete(db, image.id)

    # Очистить поле image у пользователя
    user.image = None
    await db.commit()
