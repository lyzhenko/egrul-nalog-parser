"""Парсер сведений ЕГРЮЛ с сайта egrul.nalog.ru

Файл намеренно не разбит на несколько модулей для соответствия структуре модуля из ТЗ: по ТЗ парсер оркестратора
это одна точка входа (класс, реализующий BaseParser), а разбор ответа,
выбор движка requests/playwright и нормализация карточек — детали реализации
этого же класса, а не самостоятельные переиспользуемые модули. Отдельными
файлами вынесено только то, что действительно независимо: ORM-модель
(models.py), исключения (exceptions.py) и логер (logger.py)
"""

import re
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import requests

from parsers.base import (
    BaseParser,
    CeleryParseInputSchema,
    InputType,
    ParseResultItemSchema,
    ParseResultSchema,
    TaskStatus,
)
from parsers.egrul_nalog.exceptions import (
    CaptchaRequiredError,
    EgrulApiUnavailableError,
    InvalidInputError,
    NetworkError,
    ParseStructureError,
)
from parsers.egrul_nalog.logger import parser_log
from parsers.egrul_nalog.models import EgrulCompanyCache, SessionLocal

EGRUL_BASE_URL = "https://egrul.nalog.ru/"
_RESULT_URL_TEMPLATE = "https://egrul.nalog.ru/search-result/{search_id}"
_REQUEST_TIMEOUT = 15
_POLL_INTERVAL_SECONDS = 1.0
_POLL_MAX_ATTEMPTS = 15
_USER_AGENT = "Mozilla/5.0 (compatible; EgrulNalogParser/1.0)"

# Селекторы разметки сайта — уточняются на этапе тестирования против живого DOM
_SELECTOR_QUERY_INPUT = "#query"
_SELECTOR_EXACT_CHECKBOX = "#opt_exact_match"
_SELECTOR_SEARCH_BUTTON = "#btnSearch"
_SELECTOR_RESULT_ITEM = ".res-item"
_SELECTOR_NO_RESULTS = ".not-found"
_SELECTOR_CAPTCHA = "#captcha, .captcha"

_DEBUG_HTML_DIR = Path(__file__).resolve().parents[2] / "logs" / "parsers" / "debug_html"

# Реальный набор ключей ответа внутреннего API,
# сопоставление сделано по нескольким вероятным вариантам с сохранением
# нераспознанных полей карточки в extra
_FULL_NAME_KEYS = ("n", "name", "full_name", "c")
_INN_KEYS = ("i", "inn")
_OGRN_KEYS = ("o", "ogrn")
_KPP_KEYS = ("p", "kpp")
_ADDRESS_KEYS = ("a", "address", "adr")
_DIRECTOR_KEYS = ("g", "director", "director_name", "fio", "head")

_INN_RE = re.compile(r"ИНН[:\s]*([0-9]{10,12})", re.IGNORECASE)
_OGRN_RE = re.compile(r"ОГРН[:\s]*([0-9]{13,15})", re.IGNORECASE)
_ADDRESS_RE = re.compile(r"Адрес[:\s]*(.+)", re.IGNORECASE)
_DIRECTOR_RE = re.compile(r"(?:Руководитель|Ген(?:еральный)?\s*директор)[:\s]*(.+)", re.IGNORECASE)


class EgrulNalogParser(BaseParser):
    KEY = "egrul_nalog"
    DESCRIPTION = "Парсер сведений ЕГРЮЛ с сайта egrul.nalog.ru"
    SUPPORTED_INPUT_TYPES = [InputType.INN, InputType.COMPANY_NAME]

    def __init__(self, exact_search: bool = True, region: list[str] | None = None) -> None:
        self.exact_search = exact_search
        self.region = region

    def can_handle(self, input_type: InputType, value: str) -> bool:
        """Проверяет, поддерживает ли парсер тип и формат входных данных.

        Raises:
            InvalidInputError: ИНН не из 10/12 цифр или пустое название компании.
        """
        if input_type not in self.SUPPORTED_INPUT_TYPES:
            return False

        if input_type == InputType.INN:
            if not (value.isdigit() and len(value) in (10, 12)):
                raise InvalidInputError(f"Некорректный ИНН: {value!r}")
            return True

        if input_type == InputType.COMPANY_NAME:
            if not value or not value.strip():
                raise InvalidInputError("Название компании не может быть пустым")
            return True

        return True

    def parse(self, input_data: CeleryParseInputSchema) -> ParseResultSchema:
        """Ищет каждое значение из `input_data.input_values` на egrul.nalog.ru"""
        task_id = str(uuid.uuid4())  # TODO: использовать task_id текущей Celery-задачи от оркестратора

        items = [
            self._parse_value(task_id, input_data.input_type, value, input_data.force)
            for value in input_data.input_values
        ]

        return ParseResultSchema(items=items)

    # Обработка одного значения

    def _parse_value(
        self, task_id: str, input_type: InputType, value: str, force: bool
    ) -> ParseResultItemSchema:
        parser_log.info(f"Старт парсинга: input_type={input_type.value}, value={value!r}")

        # TODO: проставить статус TaskStatus.PROCESSING в Celery (через оркестратор или колбэк)

        try:
            # TODO: кэширование — перед запросом к сайту проверить наличие свежих данных
            # в БД по task_id или input_type + value. Если есть и force != True — вернуть из кэша.

            query = value.strip()
            cards = self._fetch_cards(query)
            data = {"results": cards, "total_found": len(cards)}

            self._save_result(task_id, (input_type, value), data, from_cache=False)
            parser_log.info(f"Парсинг завершён: найдено карточек={len(cards)}")

            return ParseResultItemSchema(
                value=value,
                status=TaskStatus.COMPLETED,
                data=data,
                parsed_at=datetime.now(UTC),
                from_cache=False,
                source_url=EGRUL_BASE_URL,
            )

        except CaptchaRequiredError:
            parser_log.error(f"Обнаружена капча при поиске {input_type.value}={value!r}")
            return self._failed_result(value, "CAPTCHA")

        except ParseStructureError:
            parser_log.exception(f"Структура страницы изменилась при разборе {input_type.value}={value!r}")
            return self._failed_result(value, "PARSE_ERROR")

        except Exception as exc:
            parser_log.exception(f"Ошибка парсинга {input_type.value}={value!r}")
            return self._failed_result(value, str(exc))

    @staticmethod
    def _failed_result(value: str, error: str) -> ParseResultItemSchema:
        # TODO: проставить TaskStatus.FAILED в Celery (через оркестратор)
        # TODO: при наличии кэша — отдать его с флагом cache_warning
        return ParseResultItemSchema(value=value, status=TaskStatus.FAILED, error=error, parsed_at=datetime.now(UTC))

    def _save_result(
        self, task_id: str, input_data: tuple[InputType, str], data: dict[str, Any], from_cache: bool
    ) -> None:
        input_type, value = input_data

        with SessionLocal() as session:
            session.add(
                EgrulCompanyCache(
                    task_id=task_id,
                    input_type=input_type.value,
                    query_value=value,
                    data=data,
                    from_cache=from_cache,
                )
            )
            session.commit()

        parser_log.debug(f"Результат сохранён в БД: task_id={task_id}, query_value={value!r}")

    # Запрос к сайту

    def _fetch_cards(self, query: str) -> list[dict[str, Any]]:
        parser_log.debug("Выбор движка: попытка получить данные через внутреннее API (requests)")

        try:
            rows = self._fetch_via_requests(query)
            parser_log.debug("Данные получены через внутреннее API (requests)")
            return [self._normalize_card(row) for row in rows]
        except (EgrulApiUnavailableError, requests.RequestException) as exc:
            parser_log.debug(f"Внутреннее API недоступно ({exc}), переключение на playwright")

        cards = self._fetch_via_playwright(query)
        parser_log.debug("Данные получены через playwright")
        return cards

    def _fetch_via_requests(self, query: str) -> list[dict[str, Any]]:
        parser_log.debug(f"Отправка поискового запроса через requests: {query!r}")

        session = requests.Session()
        session.headers.update({"User-Agent": _USER_AGENT})

        # Поля и порядок соответствуют реальному запросу браузера
        # nameEq="on" — это и есть чекбокс "искать по точному соответствию наименования"
        # (без чекбокса поле в форме отсутствует вовсе, а не пустое).
        payload = {
            "vyp3CaptchaToken": "",
            "page": "",
            "query": query,
            "region": ",".join(self.region) if self.region else "",
            "PreventChromeAutocomplete": "",
        }
        if self.exact_search:
            payload["nameEq"] = "on"

        response = session.post(EGRUL_BASE_URL, data=payload, timeout=_REQUEST_TIMEOUT)
        response.raise_for_status()

        try:
            started = response.json()
        except ValueError as exc:
            raise EgrulApiUnavailableError("Внутреннее API вернуло не-JSON ответ") from exc

        if started.get("captchaRequired") or started.get("captcha"):
            raise CaptchaRequiredError("Сайт запросил ввод капчи")

        search_id = started.get("t")
        if not search_id:
            raise EgrulApiUnavailableError("Внутреннее API не вернуло идентификатор поиска")

        for _ in range(_POLL_MAX_ATTEMPTS):
            result_response = session.get(
                _RESULT_URL_TEMPLATE.format(search_id=search_id), timeout=_REQUEST_TIMEOUT
            )

            if result_response.status_code == 503:
                time.sleep(_POLL_INTERVAL_SECONDS)
                continue

            result_response.raise_for_status()

            try:
                result = result_response.json()
            except ValueError as exc:
                raise EgrulApiUnavailableError("Внутреннее API вернуло не-JSON ответ результата") from exc

            if result.get("captchaRequired") or result.get("captcha"):
                raise CaptchaRequiredError("Сайт запросил ввод капчи")

            if result.get("status") == "wait":
                time.sleep(_POLL_INTERVAL_SECONDS)
                continue

            rows = result.get("rows")
            if rows is None:
                raise EgrulApiUnavailableError("Неожиданный формат ответа внутреннего API")

            return rows

        raise EgrulApiUnavailableError("Превышено время ожидания ответа внутреннего API")

    def _fetch_via_playwright(self, query: str) -> list[dict[str, Any]]:
        from playwright.sync_api import Error as PlaywrightError
        from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
        from playwright.sync_api import sync_playwright

        parser_log.debug(f"Запуск playwright для запроса {query!r}")

        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            page = browser.new_page(user_agent=_USER_AGENT)

            try:
                # PlaywrightError — сеть/DNS/соединение, PlaywrightTimeoutError — сайт отвечает, но не успел за WINDOW_TIMEOUT.
                # Оба случая означают "сайт недоступен", а не изменение структуры страницы.
                try:
                    response = page.goto(EGRUL_BASE_URL, timeout=self.WINDOW_TIMEOUT * 1000)
                except PlaywrightError as exc:
                    reason = str(exc).splitlines()[0] if str(exc) else type(exc).__name__
                    raise NetworkError(f"Сайт egrul.nalog.ru не отвечает: {reason}") from exc

                if response is None or response.status >= 400:
                    status = response.status if response else "нет ответа"
                    raise NetworkError(f"Сайт egrul.nalog.ru вернул статус {status}")

                if page.query_selector(_SELECTOR_CAPTCHA):
                    raise CaptchaRequiredError("Обнаружена капча на странице поиска")

                try:
                    page.fill(_SELECTOR_QUERY_INPUT, query)

                    if self.exact_search:
                        page.check(_SELECTOR_EXACT_CHECKBOX)

                    page.click(_SELECTOR_SEARCH_BUTTON)
                except PlaywrightTimeoutError as exc:
                    self._dump_html_for_debug(page.content())
                    raise ParseStructureError(
                        "Не удалось найти форму поиска — структура страницы изменилась"
                    ) from exc

                if page.query_selector(_SELECTOR_CAPTCHA):
                    raise CaptchaRequiredError("Обнаружена капча на странице поиска")

                try:
                    page.wait_for_selector(
                        f"{_SELECTOR_RESULT_ITEM}, {_SELECTOR_NO_RESULTS}",
                        timeout=self.WINDOW_TIMEOUT * 1000,
                    )
                except PlaywrightTimeoutError as exc:
                    self._dump_html_for_debug(page.content())
                    raise ParseStructureError(
                        "Не удалось дождаться результатов поиска — структура страницы изменилась"
                    ) from exc

                if page.query_selector(_SELECTOR_NO_RESULTS):
                    return []

                cards = page.query_selector_all(_SELECTOR_RESULT_ITEM)
                return [self._extract_card_from_dom(card.inner_text()) for card in cards]

            finally:
                browser.close()

    # Извлечение и нормализация карточек

    def _normalize_card(self, row: dict[str, Any]) -> dict[str, Any]:
        known_keys = {
            *_FULL_NAME_KEYS,
            *_INN_KEYS,
            *_OGRN_KEYS,
            *_KPP_KEYS,
            *_ADDRESS_KEYS,
            *_DIRECTOR_KEYS,
        }

        card = {
            "full_name": self._first_value(row, _FULL_NAME_KEYS),
            "inn": self._first_value(row, _INN_KEYS),
            "ogrn": self._first_value(row, _OGRN_KEYS),
            "kpp": self._first_value(row, _KPP_KEYS),
            "address": self._first_value(row, _ADDRESS_KEYS),
            "director_name": self._first_value(row, _DIRECTOR_KEYS),
        }

        extra = {k: v for k, v in row.items() if k not in known_keys and v not in (None, "")}
        if extra:
            card["extra"] = extra

        return card

    @staticmethod
    def _first_value(row: dict[str, Any], keys: tuple[str, ...]) -> str | None:
        for key in keys:
            value = row.get(key)
            if value:
                return value
        return None

    def _extract_card_from_dom(self, text: str) -> dict[str, Any]:
        lines = [line.strip() for line in text.splitlines() if line.strip()]

        inn_match = _INN_RE.search(text)
        ogrn_match = _OGRN_RE.search(text)
        address_match = _ADDRESS_RE.search(text)
        director_match = _DIRECTOR_RE.search(text)

        return {
            "full_name": lines[0] if lines else "",
            "inn": inn_match.group(1) if inn_match else None,
            "ogrn": ogrn_match.group(1) if ogrn_match else None,
            "address": address_match.group(1).strip() if address_match else None,
            "director_name": director_match.group(1).strip() if director_match else None,
            "raw_text": text,
        }

    def _dump_html_for_debug(self, html: str) -> None:
        _DEBUG_HTML_DIR.mkdir(parents=True, exist_ok=True)
        dump_path = _DEBUG_HTML_DIR / f"{uuid.uuid4().hex}.html"
        dump_path.write_text(html, encoding="utf-8")
        parser_log.error(f"Структура страницы изменилась, HTML сохранён в {dump_path}")
