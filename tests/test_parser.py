"""Контрольные примеры из ТЗ для EgrulNalogParser.

Сеть и БД замоканы: тесты не требуют похода на egrul.nalog.ru или
подключения к MS SQL и должны проходить в любом окружении.
"""

from datetime import UTC, datetime
from unittest.mock import patch

import pytest

from app.base import CeleryParseInputSchema, InputType, TaskStatus
from app.egrul_nalog.exceptions import (
    CaptchaRequiredError,
    InvalidInputError,
    NetworkError,
)
from app.egrul_nalog.parser import EgrulNalogParser


def _input(input_type: InputType, value: str) -> CeleryParseInputSchema:
    return CeleryParseInputSchema(
        parser_key="egrul_nalog",
        input_type=input_type,
        input_values=[value],
        created_at=datetime.now(UTC),
    )


@pytest.fixture
def parser() -> EgrulNalogParser:
    return EgrulNalogParser()


# 8.1 Успешный поиск по ИНН


def test_successful_search_returns_completed_with_results(parser: EgrulNalogParser) -> None:
    card = {"full_name": "ООО РОМАШКА", "inn": "7707083893"}
    with patch.object(parser, "_fetch_cards", return_value=[card]), patch.object(parser, "_save_result"):
        result = parser.parse(_input(InputType.INN, "7707083893"))

    item = result.items[0]
    assert item.status == TaskStatus.COMPLETED
    assert item.data is not None
    assert item.data["total_found"] == 1
    assert item.data["results"][0]["inn"] == "7707083893"


# 8.2 Поиск по ИНН — не найдено


def test_empty_search_returns_completed_with_zero_results(parser: EgrulNalogParser) -> None:
    with patch.object(parser, "_fetch_cards", return_value=[]), patch.object(parser, "_save_result"):
        result = parser.parse(_input(InputType.INN, "0000000000"))

    item = result.items[0]
    assert item.status == TaskStatus.COMPLETED
    assert item.data == {"results": [], "total_found": 0}


# 8.3 Некорректный ИНН


def test_invalid_inn_raises_invalid_input_error(parser: EgrulNalogParser) -> None:
    with pytest.raises(InvalidInputError):
        parser.can_handle(InputType.INN, "123")


def test_empty_company_name_raises_invalid_input_error(parser: EgrulNalogParser) -> None:
    with pytest.raises(InvalidInputError):
        parser.can_handle(InputType.COMPANY_NAME, "   ")


# Обработка технической ошибки: парсер не падает,
# возвращает FAILED с текстом/кодом ошибки.


def test_captcha_returns_failed_without_raising(parser: EgrulNalogParser) -> None:
    with patch.object(parser, "_fetch_cards", side_effect=CaptchaRequiredError("captcha")):
        result = parser.parse(_input(InputType.INN, "7707083893"))

    item = result.items[0]
    assert item.status == TaskStatus.FAILED
    assert item.error == "CAPTCHA"


def test_network_error_returns_failed_without_raising(parser: EgrulNalogParser) -> None:
    with patch.object(parser, "_fetch_cards", side_effect=NetworkError("сайт egrul.nalog.ru не отвечает")):
        result = parser.parse(_input(InputType.INN, "7707083893"))

    item = result.items[0]
    assert item.status == TaskStatus.FAILED
    assert item.error is not None
    assert "не отвечает" in item.error
