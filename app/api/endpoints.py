"""API endpoint'ы для поиска организаций ЕГРЮЛ."""

from fastapi import APIRouter, HTTPException, Path

from app.base import InputType
from app.models.schemas import (
    ErrorResponse,
    HealthResponse,
    SearchByInnRequest,
    SearchByNameRequest,
    SearchRequest,
    SearchResponse,
)
from app.services.parser_service import check_database, get_cached, search

router = APIRouter()


@router.get("/", tags=["root"])
def root():
    """API для поиска организаций ЕГРЮЛ.

    Документация: /docs
    """
    return {
        "service": "EGRUL Nalog Parser API",
        "version": "1.0.0",
        "docs": "/docs",
        "endpoints": {
            "GET /health": "Проверка здоровья сервиса",
            "POST /search": "Универсальный поиск",
            "POST /search/by-inn": "Поиск по ИНН",
            "POST /search/by-name": "Поиск по названию",
            "GET /cache/{query_value}": "Получить кэшированный результат",
        },
    }


@router.get("/health", response_model=HealthResponse, tags=["health"])
def health():
    """Проверка здоровья сервиса."""
    db_status = check_database()
    return HealthResponse(
        status="ok",
        database=db_status,
        version="1.0.0",
    )


@router.post(
    "/search",
    response_model=SearchResponse,
    responses={400: {"model": ErrorResponse}, 500: {"model": ErrorResponse}},
    tags=["search"],
)
def search_organizations(request: SearchRequest):
    """Универсальный поиск организаций.

    Ищет организации по ИНН или названию.
    """
    try:
        result = search(request.value, request.input_type)
        return SearchResponse(
            items=result["items"],
            total_found=result["total_found"],
            input_type=result["input_type"],
            query_value=result["query_value"],
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка поиска: {str(e)}")


@router.post(
    "/search/by-inn",
    response_model=SearchResponse,
    responses={400: {"model": ErrorResponse}, 500: {"model": ErrorResponse}},
    tags=["search"],
)
def search_by_inn(request: SearchByInnRequest):
    """Поиск организаций по ИНН.

    Принимает 10 или 12 цифр ИНН.
    """
    try:
        result = search(request.inn, InputType.INN)
        return SearchResponse(
            items=result["items"],
            total_found=result["total_found"],
            input_type=InputType.INN,
            query_value=request.inn,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка поиска: {str(e)}")


@router.post(
    "/search/by-name",
    response_model=SearchResponse,
    responses={400: {"model": ErrorResponse}, 500: {"model": ErrorResponse}},
    tags=["search"],
)
def search_by_name(request: SearchByNameRequest):
    """Поиск организаций по названию.

    Ищет организации по полному или частичному названию.
    """
    try:
        result = search(request.name, InputType.COMPANY_NAME)
        return SearchResponse(
            items=result["items"],
            total_found=result["total_found"],
            input_type=InputType.COMPANY_NAME,
            query_value=request.name,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка поиска: {str(e)}")


@router.get(
    "/cache/{query_value}",
    responses={404: {"model": ErrorResponse}},
    tags=["cache"],
)
def get_cache(query_value: str = Path(..., description="Значение для поиска (ИНН или название)")):
    """Получить кэшированный результат по значению.

    Возвращает кэш, если он есть и не истёк (TTL 24 часа).
    """
    result = get_cached(query_value)
    if result is None:
        raise HTTPException(status_code=404, detail=f"Кэш не найден для: {query_value}")
    return result
