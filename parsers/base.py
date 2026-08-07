"""Базовый класс парсера с общей логикой кэширования и выполнения."""

from abc import ABC, abstractmethod
from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from pydantic import BaseModel


class InputType(StrEnum):
    """Типы входных данных, которые могут обрабатывать парсеры."""
    INN = "inn"
    FIO = "fio"
    COMPANY_NAME = "company_name"
    LAWYER_REG_NUMBER = "lawyer_reg_number"


class TaskStatus(StrEnum):
    """Статусы обработки задачи парсера."""
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


# ---------------------------------------------------------------------------
# Входные данные для Celery-задачи парсера
# ---------------------------------------------------------------------------

class CeleryParseInputSchema(BaseModel):
    """Схема входных данных для задачи парсера в Celery.

    Единый контракт между оркестратором и всеми парсерами.
    Используется при отправке задачи в Celery и её получении воркером.

    Attributes:
        parser_key: Уникальный ключ парсера.
        input_type: Тип входных данных.
        input_values: Список значений для парсинга.
        force: Флаг принудительного парсинга, игнорирующего кэш.
    """
    parser_key: str
    input_type: InputType
    input_values: list[str]
    force: bool = False
    created_at: datetime


# ---------------------------------------------------------------------------
# Результат обработки одного значения
# ---------------------------------------------------------------------------

class ParseResultItemSchema(BaseModel):
    """Результат парсинга одного значения.

    Attributes:
        value: Исходное значение (ИНН, название и т.д.).
        status: Статус обработки этого значения.
        data: Результат парсинга при успехе.
        error: Текст ошибки при неудаче.
        parsed_at: Время парсинга.
        from_cache: Взято из кэша.
        cache_task_id: UUID задачи, из которой взят кэш.
        source_url: URL, с которого получены данные.
    """
    value: str
    status: TaskStatus
    data: dict[str, Any] | None = None
    error: str | None = None
    parsed_at: datetime | None = None
    from_cache: bool = False
    cache_task_id: UUID | None = None
    source_url: str | None = None


# ---------------------------------------------------------------------------
# Результат работы парсера
# ---------------------------------------------------------------------------

class ParseResultSchema(BaseModel):
    """Результат парсинга.

    Attributes:
        items: Список результатов по каждому значению.
    """
    items: list[ParseResultItemSchema]


# ---------------------------------------------------------------------------
# Абстрактный базовый класс парсера
# ---------------------------------------------------------------------------

class BaseParser(ABC):
    """Абстрактный парсер.

    Определяет контракт для всех парсеров:
    - Идентификация (KEY, DESCRIPTION)
    - Поддерживаемые типы (SUPPORTED_INPUT_TYPES)
    - Проверка возможности обработки (can_handle)
    - Парсинг (parse)
    """

    KEY: str
    DESCRIPTION: str | None = None
    SUPPORTED_INPUT_TYPES: list[InputType]
    WINDOW_TIMEOUT: int = 60  # секунд
    VERSION: str = "1.0.0"

    def __init_subclass__(cls, **kwargs) -> None:
        """Проверяет, что наследник определил обязательные атрибуты."""
        super().__init_subclass__(**kwargs)

        if not isinstance(cls.KEY, str) or not cls.KEY:
            raise TypeError(
                f"{cls.__name__}: KEY должен быть непустой строкой. "
                f"Укажите уникальный ключ парсера."
            )

        if not cls.SUPPORTED_INPUT_TYPES:
            raise TypeError(
                f"{cls.__name__}: SUPPORTED_INPUT_TYPES не может быть пустым. "
                f"Укажите список поддерживаемых типов."
            )

        for item in cls.SUPPORTED_INPUT_TYPES:
            if not isinstance(item, InputType):
                raise TypeError(
                    f"{cls.__name__}: SUPPORTED_INPUT_TYPES должен содержать только InputType. "
                    f"Найдено: {type(item).__name__}"
                )

        if not isinstance(cls.WINDOW_TIMEOUT, int) or cls.WINDOW_TIMEOUT < 1:
            raise TypeError(
                f"{cls.__name__}: WINDOW_TIMEOUT должен быть положительным целым числом. "
                f"Укажите время окна ожидания в секундах."
            )

        if not isinstance(cls.VERSION, str) or not cls.VERSION:
            raise TypeError(
                f"{cls.__name__}: VERSION должен быть непустой строкой. "
                f"Укажите версию парсера."
            )

    # ------------------------------------------------------------------
    # Идентификация
    # ------------------------------------------------------------------

    def get_version(self) -> str:
        """Возвращает версию парсера."""
        return self.VERSION

    def get_key(self) -> str:
        """Возвращает уникальный ключ парсера."""
        return self.KEY

    def get_description(self) -> str | None:
        """Возвращает описание парсера."""
        return self.DESCRIPTION

    def health_check(self) -> bool:
        """Проверка готовности парсера к работе.

        Returns:
            True, если парсер готов принимать задачи.
        """
        return True

    # ------------------------------------------------------------------
    # Поддерживаемые типы
    # ------------------------------------------------------------------

    def get_supported_input_types(self) -> list[InputType]:
        """Возвращает список поддерживаемых типов входных данных."""
        return self.SUPPORTED_INPUT_TYPES

    # ------------------------------------------------------------------
    # Обязательные методы (контракт)
    # ------------------------------------------------------------------

    @abstractmethod
    def can_handle(self, input_type: InputType, value: str) -> bool:
        """Проверяет, может ли парсер обработать входные данные.

        Raises:
            InvalidInputError: Если данные подходят по типу, но невалидны по формату.
        """
        ...

    @abstractmethod
    def parse(self, input_data: CeleryParseInputSchema) -> ParseResultSchema:
        """Выполняет парсинг данных."""
        ...
