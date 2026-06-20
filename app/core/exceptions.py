class AppException(Exception):
    """Базовый класс для всех бизнес-исключений приложения."""

    status_code: int = 500
    error_code: str = "internal_error"

    def __init__(self, message: str):
        self.message = message
        super().__init__(message)


class ForbiddenException(AppException):
    """403 — недостаточно прав для выполнения операции."""

    status_code = 403
    error_code = "forbidden"


class NotFoundException(AppException):
    """404 — запрашиваемый ресурс не найден."""

    status_code = 404
    error_code = "not_found"


class BusinessValidationException(AppException):
    """400 — нарушение бизнес-правил (не покрывается схемами Pydantic)."""

    status_code = 400
    error_code = "business_validation_error"


class ConflictException(AppException):
    """409 — конфликт состояния: нарушение уникальности или недопустимый переход статуса."""

    status_code = 409
    error_code = "conflict"
