from core.auth.fastapi_users import current_user
from core.exceptions import ForbiddenException, NotFoundException
from db.db_helper import db_helper
from fastapi import Depends, Form
from models.image import ImageEntityType
from models.user import User, UserRole
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession


async def check_upload_permission(
    entity_type: ImageEntityType = Form(...),
    entity_id: int = Form(...),
    user: User = Depends(current_user),
    db: AsyncSession = Depends(db_helper.session_getter),
) -> None:
    """
    Проверяет права на загрузку изображения.

    - game только admin/moderator
    - user только сам пользователь (entity_id == user.id)
    - review только автор отзыва
    """
    is_staff = user.role in (UserRole.ADMIN, UserRole.MODERATOR)

    if entity_type == ImageEntityType.game:
        if not is_staff:
            raise ForbiddenException("Загрузка изображений игр доступна только модераторам и администраторам")

    elif entity_type == ImageEntityType.user:
        if entity_id != user.id:
            raise ForbiddenException("Вы можете загружать фото только в свой профиль")

    elif entity_type == ImageEntityType.review:
        from models.game_review import GameReview

        result = await db.execute(select(GameReview).where(GameReview.review_id == entity_id))
        review = result.scalar_one_or_none()

        if not review:
            raise NotFoundException(f"Отзыв с id={entity_id} не найден")

        if review.user_id != user.id and not is_staff:
            raise ForbiddenException("Вы можете загружать фото только к своим отзывам")
