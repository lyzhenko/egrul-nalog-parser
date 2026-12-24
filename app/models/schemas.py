"""Pydantic-схемы для API запросов и ответов."""

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class InputType(str, Enum):
    """Тип входных данных для поиска."""

    INN = "inn"
    COMPANY_NAME = "company_name"


class SearchRequest(BaseModel):
    """Запрос на поиск организаций."""

    input_type: InputType = Field(..., description="Тип входных данных: inn или company_name")
    value: str = Field(..., min_length=1, max_length=256, description="Значение для поиска (ИНН или название)")


class SearchByInnRequest(BaseModel):
    """Запрос на поиск по ИНН."""

    inn: str = Field(..., min_length=10, max_length=12, description="ИНН организации (10 или 12 цифр)")


class SearchByNameRequest(BaseModel):
    """Запрос на поиск по названию."""

    name: str = Field(..., min_length=1, max_length=256, description="Название организации")


class CompanyCard(BaseModel):
    """Карточка организации."""

    full_name: str | None = None
    inn: str | None = None
    ogrn: str | None = None
    kpp: str | None = None
    address: str | None = None
    director_name: str | None = None
    extra: dict[str, Any] | None = None


class SearchResponse(BaseModel):
    """Ответ с результатами поиска."""

    items: list[CompanyCard] = Field(..., description="Список найденных организаций")
    total_found: int = Field(..., description="Общее количество найденных организаций")
    input_type: InputType = Field(..., description="Тип входных данных")
    query_value: str = Field(..., description="Значение, по которому производился поиск")


class ErrorResponse(BaseModel):
    """Ответ при ошибке."""

    error: str = Field(..., description="Код ошибки")
    detail: str = Field(..., description="Описание ошибки")


class HealthResponse(BaseModel):
    """Ответ проверки здоровья сервиса."""

    status: str = Field(..., description="Статус сервиса")
    database: str = Field(..., description="Статус подключения к БД")
    version: str = Field(..., description="Версия сервиса")
