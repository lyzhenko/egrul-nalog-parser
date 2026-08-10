"""Ручной запуск EgrulNalogParser против настоящего egrul.nalog.ru.

Примеры:
    python main.py 7712345678
    python main.py --type company_name "Ромашка"
    python main.py 7712345678 --save   # сохранить результат в БД (нужен настроенный EGRUL_DATABASE_URL)
    python main.py 7712345678 --engine playwright   # форсировать playwright, без fallback на requests
    python main.py 7712345678 --engine requests      # форсировать requests, без fallback на playwright
"""

import argparse
import sys
from datetime import UTC, datetime

from parsers.base import CeleryParseInputSchema, InputType
from parsers.egrul_nalog import EgrulNalogParser
from parsers.egrul_nalog.exceptions import InvalidInputError

if sys.platform == "win32":
    # Консоль Windows по умолчанию использует cp1251 и падает на юникод-символах
    # (например, в тексте ошибок playwright), поэтому явно переключаемся на UTF-8.
    sys.stdout.reconfigure(encoding="utf-8")


def _fetch_forced(parser: EgrulNalogParser, engine: str, query: str) -> list[dict]:
    """Вызывает конкретный движок парсера напрямую, без авто-fallback requests -> playwright."""
    if engine == "requests":
        rows = parser._fetch_via_requests(query)
        return [parser._normalize_card(row) for row in rows]
    return parser._fetch_via_playwright(query)


def main() -> None:
    arg_parser = argparse.ArgumentParser(description=__doc__)
    arg_parser.add_argument("value", help="ИНН (10/12 цифр) или название компании")
    arg_parser.add_argument(
        "--type", choices=["inn", "company_name"], default="inn", help="Тип входных данных (по умолчанию: inn)"
    )
    arg_parser.add_argument(
        "--save", action="store_true", help="Сохранить результат в БД (нужен настроенный EGRUL_DATABASE_URL)"
    )
    arg_parser.add_argument(
        "--engine",
        choices=["auto", "requests", "playwright"],
        default="auto",
        help=(
            "Какой движок использовать (по умолчанию: auto — requests, "
            "а при недоступности внутреннего API — fallback на playwright). "
            "requests/playwright форсируют конкретный движок без fallback — "
            "удобно, чтобы отдельно проверить, что именно работает/блокируется в конкретной сети."
        ),
    )
    args = arg_parser.parse_args()

    input_type = InputType(args.type)
    parser = EgrulNalogParser()

    if args.engine != "auto":
        parser._fetch_cards = lambda query, _engine=args.engine: _fetch_forced(parser, _engine, query)

    try:
        parser.can_handle(input_type, args.value)
    except InvalidInputError as exc:
        print(f"Некорректный ввод: {exc}")
        raise SystemExit(1)

    if not args.save:
        # По умолчанию не пишем в БД, чтобы скрипт можно было запустить без настроенного MS SQL.
        parser._save_result = lambda *a, **kw: None

    request = CeleryParseInputSchema(
        parser_key=parser.KEY,
        input_type=input_type,
        input_values=[args.value],
        created_at=datetime.now(UTC),
    )

    result = parser.parse(request)
    print(result.model_dump_json(indent=2, exclude_none=True))


if __name__ == "__main__":
    main()
