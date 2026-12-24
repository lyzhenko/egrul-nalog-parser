"""Сервисный слой для работы с парсером ЕГРЮЛ."""

from datetime import UTC, datetime

from sqlalchemy import text

from app.base import InputType
from app.egrul_nalog import EgrulNalogParser
from app.egrul_nalog.config import CACHE_TTL_SECONDS
from app.egrul_nalog.models import EgrulCompanyCache, SessionLocal

_parser = EgrulNalogParser(exact_search=True)


def _get_cached_result(query_value: str, input_type: InputType) -> dict | None:
    """Проверяет наличие свежих данных в кэше."""
    with SessionLocal() as session:
        record = (
            session.query(EgrulCompanyCache)
            .filter(
                EgrulCompanyCache.query_value == query_value,
                EgrulCompanyCache.input_type == input_type.value,
            )
            .order_by(EgrulCompanyCache.updated_at.desc())
            .first()
        )

        if record and (datetime.now(UTC) - record.updated_at.replace(tzinfo=UTC)).total_seconds() < CACHE_TTL_SECONDS:
            return record.data

        return None


def _save_result(query_value: str, input_type: InputType, data: dict) -> None:
    """Сохраняет результат в кэш."""
    with SessionLocal() as session:
        session.add(
            EgrulCompanyCache(
                task_id="fastapi",
                input_type=input_type.value,
                query_value=query_value,
                data=data,
                from_cache=False,
            )
        )
        session.commit()


def search(query_value: str, input_type: InputType) -> dict:
    """Выполняет поиск организаций."""
    # Проверяем кэш
    cached = _get_cached_result(query_value, input_type)
    if cached:
        return {
            "items": cached.get("results", []),
            "total_found": cached.get("total_found", 0),
            "input_type": input_type,
            "query_value": query_value,
            "from_cache": True,
        }

    # Выполняем поиск
    from app.base import CeleryParseInputSchema

    request = CeleryParseInputSchema(
        parser_key=_parser.KEY,
        input_type=input_type,
        input_values=[query_value],
        force=False,
        created_at=datetime.now(UTC),
    )

    result = _parser.parse(request)

    if not result.items:
        return {
            "items": [],
            "total_found": 0,
            "input_type": input_type,
            "query_value": query_value,
            "from_cache": False,
        }

    item = result.items[0]
    if item.status.value == "failed":
        raise Exception(f"Ошибка поиска: {item.error}")

    data = item.data or {}
    cards = data.get("results", [])

    # Сохраняем в кэш
    _save_result(query_value, input_type, data)

    return {
        "items": cards,
        "total_found": data.get("total_found", 0),
        "input_type": input_type,
        "query_value": query_value,
        "from_cache": False,
    }


def get_cached(query_value: str) -> dict | None:
    """Получает кэшированный результат по значению."""
    # Проверяем оба типа ввода
    for input_type in [InputType.INN, InputType.COMPANY_NAME]:
        cached = _get_cached_result(query_value, input_type)
        if cached:
            return {
                "items": cached.get("results", []),
                "total_found": cached.get("total_found", 0),
                "input_type": input_type.value,
                "query_value": query_value,
                "from_cache": True,
            }
    return None


def check_database() -> str:
    """Проверяет подключение к БД."""
    try:
        session = SessionLocal()
        session.execute(text("SELECT 1"))
        session.close()
        return "connected"
    except Exception as exc:
        return f"disconnected: {exc}"
