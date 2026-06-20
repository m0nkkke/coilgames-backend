import uuid
from typing import Annotated

from api.dependencies.auth.user_role import require_moderator, require_redactor
from api.dependencies.s3dep import get_s3_service
from core.auth.fastapi_users import current_optional_user, current_user
from core.config import settings
from core.exceptions import ForbiddenException, NotFoundException
from crud.games.game import game_crud
from crud.games.game_review import game_review_crud
from crud.games.review_reaction import review_reaction_crud
from crud.image import image_crud
from db.db_helper import db_helper
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from models.image import Image, ImageEntityType
from models.user import User
from schemas.games.game_review import (
    GameReviewCreate,
    GameReviewListResponse,
    GameReviewModerate,
    GameReviewResponse,
    GameReviewUpdate,
    GameReviewWithImagesResponse,
    GameReviewWithReactionsResponse,
)
from schemas.image import ImageResponse
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix=f"{settings.api.v1.games}/reviews", tags=["reviews"])


@router.post("/", response_model=GameReviewWithImagesResponse, status_code=status.HTTP_201_CREATED, summary="Создать отзыв")
async def create_review(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    user: Annotated[User, Depends(current_user)],
    game_id: int = Form(..., gt=0),
    rating: int | None = Form(None, ge=1, le=5),
    title: str | None = Form(None, max_length=300),
    content: str | None = Form(None),
    images: list[UploadFile] | None = File(default=None),
):
    game = await game_crud.get(db, game_id)
    if not game:
        raise NotFoundException(f"Игра с ID {game_id} не найдена")

    data = GameReviewCreate(
        game_id=game_id,
        rating=rating,
        title=title,
        content=content,
    )
    review = await game_review_crud.create(db, data, user.id, author_name=user.display_name)

    uploaded_images = []
    allowed_types = {"image/jpeg", "image/png", "image/webp", "image/gif"}
    s3 = get_s3_service()

    for i, image_file in enumerate(images or []):
        if not image_file.filename:
            continue
        if image_file.content_type not in allowed_types:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Недопустимый тип файла: {image_file.filename}")
        content_bytes = await image_file.read()
        if not content_bytes:
            continue

        ext = image_file.filename.rsplit(".", 1)[-1] if "." in image_file.filename else "jpg"
        s3_path = f"images/review/{review.review_id}/{uuid.uuid4()}.{ext}"
        await s3.upload_file(content_bytes, s3_path, image_file.content_type)

        image = Image(
            entity_type=ImageEntityType.review,
            entity_id=review.review_id,
            url=s3_path,
            file_size=len(content_bytes),
            mime_type=image_file.content_type,
            is_primary=(i == 0),
            weight=i,
            uploaded_by=user.id,
        )
        db.add(image)
        uploaded_images.append(image)

    if uploaded_images:
        await db.commit()
        for img in uploaded_images:
            await db.refresh(img)

    reaction_stats = await review_reaction_crud.get_reaction_stats(db, review.review_id, user.id)

    return GameReviewWithImagesResponse(
        **GameReviewResponse.model_validate(review).model_dump(),
        images=[ImageResponse.model_validate(img) for img in uploaded_images],
        reaction_stats=reaction_stats,
        user_image=user.image if user else None,
    )


@router.get("/", response_model=GameReviewListResponse, summary="Получить список отзывов")
async def get_reviews(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    user: Annotated[User | None, Depends(current_optional_user)],
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    sort_by: str = Query(
        "created_at_desc",
        description="Сортировка: created_at_desc, likes_desc, likes_asc, positive, negative",
    ),
):
    reviews, total = await game_review_crud.get_all(db, skip, limit, True, sort_by)
    avg_rating = await game_review_crud.calculate_global_average_rating(db)

    reviews_with_reactions = []
    for review in reviews:
        reaction_stats = await review_reaction_crud.get_reaction_stats(db, review.review_id, user.id if user else None)
        reviews_with_reactions.append(
            GameReviewWithImagesResponse(
                **GameReviewResponse.model_validate(review).model_dump(),
                reaction_stats=reaction_stats,
                user_image=review.user.image if review.user else None,
                images=[ImageResponse.model_validate(img) for img in review.images],
            )
        )

    return GameReviewListResponse(
        reviews=reviews_with_reactions,
        total=total,
        average_rating=avg_rating,
    )


@router.get("/game/{game_id}", response_model=GameReviewListResponse, summary="Получить отзывы игры")
async def get_reviews_by_game(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    user: Annotated[User | None, Depends(current_optional_user)],
    game_id: int,
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    approved_only: bool = Query(True, description="Только одобренные"),
):
    if not user:
        approved_only = True

    reviews, total = await game_review_crud.get_by_game(db, game_id, skip, limit, approved_only)
    avg_rating, _ = await game_review_crud.calculate_average_rating(db, game_id)

    reviews_with_reactions = []
    for review in reviews:
        reaction_stats = await review_reaction_crud.get_reaction_stats(db, review.review_id, user.id if user else None)
        reviews_with_reactions.append(
            GameReviewWithImagesResponse(
                **GameReviewResponse.model_validate(review).model_dump(),
                reaction_stats=reaction_stats,
                user_image=review.user.image if review.user else None,
                images=[ImageResponse.model_validate(img) for img in review.images],
            )
        )

    return GameReviewListResponse(reviews=reviews_with_reactions, total=total, average_rating=avg_rating)


@router.get(
    "/user/{user_id}",
    response_model=GameReviewListResponse,
    dependencies=[Depends(require_moderator)],
    summary="Получить отзывы пользователя",
)
async def get_reviews_by_user(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    user: Annotated[User, Depends(current_user)],
    user_id: int,
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
):
    reviews, total = await game_review_crud.get_by_user(db, user_id, skip, limit)

    # Считаем средний рейтинг по отзывам пользователя
    ratings = [r.rating for r in reviews if r.rating is not None]
    avg_rating = sum(ratings) / len(ratings) if ratings else 0.0

    reviews_with_reactions = []
    for review in reviews:
        reaction_stats = await review_reaction_crud.get_reaction_stats(db, review.review_id, user.id if user else None)
        reviews_with_reactions.append(
            GameReviewWithImagesResponse(
                **GameReviewResponse.model_validate(review).model_dump(),
                reaction_stats=reaction_stats,
                user_image=review.user.image if review.user else None,
                images=[ImageResponse.model_validate(img) for img in review.images],
            )
        )

    return GameReviewListResponse(reviews=reviews_with_reactions, total=total, average_rating=avg_rating)


@router.get(
    "/pending",
    response_model=GameReviewListResponse,
    dependencies=[Depends(require_redactor)],
    summary="Получить отзывы на модерации",
)
async def get_pending_reviews(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    user: Annotated[User, Depends(current_user)],
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
):
    reviews, total = await game_review_crud.get_pending_reviews(db, skip, limit)

    reviews_with_reactions = []
    for review in reviews:
        reaction_stats = await review_reaction_crud.get_reaction_stats(db, review.review_id, user.id if user else None)
        reviews_with_reactions.append(
            GameReviewWithImagesResponse(
                **GameReviewResponse.model_validate(review).model_dump(),
                reaction_stats=reaction_stats,
                user_image=review.user.image if review.user else None,
                images=[ImageResponse.model_validate(img) for img in review.images],
            )
        )

    # pending отзывы не одобрены — рейтинг не считаем
    return GameReviewListResponse(reviews=reviews_with_reactions, total=total, average_rating=0.0)


@router.get("/{review_id}", response_model=GameReviewWithImagesResponse, summary="Получить отзыв")
async def get_review(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    review_id: int,
    user: Annotated[int | None, Depends(current_optional_user)],
):
    """Получить отзыв по ID с изображениями"""
    review = await game_review_crud.get(db, review_id)
    if not review:
        raise NotFoundException(f"Отзыв с ID {review_id} не найден")

    # Получение статистики реакций
    reaction_stats = await review_reaction_crud.get_reaction_stats(db, review_id, user.id if user else None)

    return GameReviewWithImagesResponse(
        **GameReviewResponse.model_validate(review).model_dump(),
        reaction_stats=reaction_stats,
        user_image=review.user.image if review.user else None,
        images=[ImageResponse.model_validate(img) for img in review.images],
    )


@router.post(
    "/{review_id}/images", response_model=ImageResponse, status_code=status.HTTP_201_CREATED, summary="Загрузить фото к отзыву"
)
async def upload_review_image(
    review_id: int,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    user: Annotated[User, Depends(current_user)],
    file: UploadFile = File(...),
    alt_text: str | None = Form(None),
):
    """Загрузить изображение к отзыву. Только автор отзыва или модератор."""
    # Проверка отзыва
    review = await game_review_crud.get(db, review_id)
    if not review:
        raise NotFoundException(f"Отзыв с ID {review_id} не найден")

    # Проверка прав
    is_staff = user.role in ("admin", "moderator")
    if review.user_id != user.id and not is_staff:
        raise ForbiddenException("Вы можете загружать фото только к своим отзывам")

    # Валидация типа файла
    allowed_types = {"image/jpeg", "image/png", "image/webp", "image/gif"}
    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=f"Недопустимый тип файла. Разрешены: {', '.join(allowed_types)}"
        )

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Файл пустой")

    # Загрузка в S3
    ext = file.filename.rsplit(".", 1)[-1] if file.filename and "." in file.filename else "jpg"
    s3_path = f"images/review/{review_id}/{uuid.uuid4()}.{ext}"
    s3 = get_s3_service()
    await s3.upload_file(content, s3_path, file.content_type)

    # Подсчет существующих фото — первое будет primary
    existing = await game_review_crud.get_review_images(db, review_id)
    is_primary = len(existing) == 0

    # Сохранение в БД
    image = Image(
        entity_type=ImageEntityType.review,
        entity_id=review_id,
        url=s3_path,
        alt_text=alt_text,
        file_size=len(content),
        mime_type=file.content_type,
        is_primary=is_primary,
        weight=len(existing),
        uploaded_by=user.id,
    )
    db.add(image)
    await db.commit()
    await db.refresh(image)

    return image


@router.delete("/{review_id}/images/{image_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Удалить фото отзыва")
async def delete_review_image(
    review_id: int,
    image_id: int,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    user: Annotated[User, Depends(current_user)],
):
    review = await game_review_crud.get(db, review_id)
    if not review:
        raise NotFoundException(f"Отзыв с ID {review_id} не найден")

    is_staff = user.role in ("admin", "moderator")
    if review.user_id != user.id and not is_staff:
        raise ForbiddenException("Нет прав на удаление фото этого отзыва")

    image = await image_crud.get(db, image_id)
    if not image or image.entity_id != review_id or image.entity_type != ImageEntityType.review:
        raise NotFoundException(f"Изображение с ID {image_id} не найдено")

    s3 = get_s3_service()
    await s3.delete_file(image.url)
    await db.delete(image)
    await db.commit()


@router.put("/{review_id}", response_model=GameReviewWithReactionsResponse, summary="Обновить отзыв")
async def update_review(
    review_id: int,
    data: GameReviewUpdate,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    user: Annotated[User, Depends(current_user)],
):
    """Обновить отзыв"""
    # Проверяем что отзыв принадлежит пользователю
    review = await game_review_crud.get(db, review_id)
    if not review:
        raise NotFoundException(f"Отзыв с ID {review_id} не найден")
    if review.user.id != user.id:
        raise ForbiddenException("Вы можете редактировать только свои отзывы")
    updated_review = await game_review_crud.update(db, review_id, data)

    reaction_stats = await review_reaction_crud.get_reaction_stats(db, review_id, user.id if user else None)

    return GameReviewWithReactionsResponse(
        **updated_review.__dict__,
        reaction_stats=reaction_stats,
        user_image=review.user.image if review.user else None,
    )


@router.patch(
    "/{review_id}/moderate",
    response_model=GameReviewResponse,
    dependencies=[Depends(require_moderator)],
    summary="Модерировать отзыв",
)
async def moderate_review(
    review_id: int,
    data: GameReviewModerate,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
):
    review = await game_review_crud.moderate(db, review_id, data)

    avg_rating, review_count = await game_review_crud.calculate_average_rating(db, review.game_id)
    await game_crud.update_rating(db, review.game_id, avg_rating, review_count)

    return review


@router.delete("/{review_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Удалить отзыв")
async def delete_review(
    review_id: int,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    user: Annotated[User, Depends(current_user)],
):
    """Удалить отзыв"""
    # Проверяем что отзыв принадлежит пользователю
    review = await game_review_crud.get(db, review_id)
    if not review:
        raise NotFoundException(f"Отзыв с ID {review_id} не найден")

    if review.user.id != user.id:
        raise ForbiddenException("Вы можете удалять только свои отзывы")

    await game_review_crud.delete(db, review_id)
    avg_rating, review_count = await game_review_crud.calculate_average_rating(db, review.game_id)
    await game_crud.update_rating(db, review.game_id, avg_rating, review_count)
    return None
