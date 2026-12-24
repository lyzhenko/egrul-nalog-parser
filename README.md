# egrul-nalog-parser

Парсер сведений о юридических лицах с сайта [egrul.nalog.ru](https://egrul.nalog.ru/) (официальный сервис ФНС «Прозрачный бизнес»). Запущен как FastAPI-сервис с поддержкой SQLite (по умолчанию) и PostgreSQL.

## Содержание

- [Назначение](#назначение)
- [Структура проекта](#структура-проекта)
- [API](#api)
  - [Endpoint'ы](#endpointы)
  - [Примеры запросов](#примеры-запросов)
  - [Swagger UI](#swagger-ui)
- [Установка](#установка)
- [Запуск](#запуск)
  - [Локально](#локально)
  - [Docker](#docker)
- [Конфигурация](#конфигурация)
- [Запуск тестов](#запуск-тестов)
- [Известные ограничения](#известные-ограничения)

## Назначение

`EgrulNalogParser` ищет организации на egrul.nalog.ru по одному из двух типов входных данных:

- `InputType.INN` — ИНН (10 или 12 цифр);
- `InputType.COMPANY_NAME` — название организации.

Парсер сначала пытается получить данные через внутреннее HTTP API сайта (`requests`), а при его недоступности — переключается на рендеринг страницы через `playwright` (headless Chromium). Результат кэшируется в базе данных.

## Структура проекта

```
app/
├── main.py                   # FastAPI приложение
├── config.py                 # конфигурация приложения (port, title)
├── base.py                   # общий контракт BaseParser для всех парсеров
├── egrul_nalog/
│   ├── __init__.py           # экспорт EgrulNalogParser
│   ├── parser.py              # логика парсера: поиск, fallback requests → playwright,
│   │                          #   нормализация карточек, сохранение в БД
│   ├── models.py              # ORM-модель кэша (EgrulCompanyCache) и подключение к БД
│   ├── config.py              # конфигурация (DB_TYPE, DATABASE_URL, CACHE_TTL)
│   ├── exceptions.py          # исключения парсера (капча, невалидный ввод, сеть и т.д.)
│   └── logger.py               # отдельный loguru-sink компонента "parsers"
├── api/
│   └── endpoints.py          # API endpoint'ы
├── models/
│   └── schemas.py            # Pydantic-схемы для запросов/ответов
└── services/
    └── parser_service.py     # сервисный слой для работы с парсером
tests/
└── test_parser.py            # контрольные примеры из ТЗ
```

> **Почему `parser.py` не разбит на несколько файлов.** По ТЗ каждый парсер — это самостоятельный модуль с одной точкой входа: класс, реализующий `BaseParser` (методы `can_handle`/`parse`, атрибуты `KEY`/`SUPPORTED_INPUT_TYPES`), который оркестратор импортирует и регистрирует как единое целое. Внутренняя логика (выбор движка `requests`/`playwright`, разбор ответа, извлечение карточек) — это детали реализации одного и того же парсера, а не отдельные переиспользуемые модули, поэтому она намеренно оставлена внутри `EgrulNalogParser` одним файлом. На отдельные файлы вынесено только то, что действительно самостоятельно: ORM-модель (`models.py`), исключения (`exceptions.py`) и логер (`logger.py`).

## API

### Endpoint'ы

| Метод | Путь | Описание |
|---|---|---|
| `GET` | `/` | Описание API + Swagger UI |
| `GET` | `/api/v1/health` | Проверка здоровья (статус + БД) |
| `POST` | `/api/v1/search` | Универсальный поиск (input_type + value) |
| `POST` | `/api/v1/search/by-inn` | Поиск по ИНН |
| `POST` | `/api/v1/search/by-name` | Поиск по названию |
| `GET` | `/api/v1/cache/{query_value}` | Получить кэшированный результат |

### Примеры запросов

**Поиск по ИНН:**

```bash
curl -X POST http://localhost:8000/api/v1/search/by-inn \
  -H "Content-Type: application/json" \
  -d '{"inn": "7712345678"}'
```

**Ответ:**

```json
{
  "items": [
    {
      "full_name": "ООО \"РОМАШКА\"",
      "inn": "7712345678",
      "ogrn": "1027700000000",
      "kpp": "771001001",
      "address": null,
      "director_name": "Иванов Иван Иванович",
      "extra": { "rn": "Г.Москва" }
    }
  ],
  "total_found": 1,
  "input_type": "inn",
  "query_value": "7712345678"
}
```

**Универсальный поиск:**

```bash
curl -X POST http://localhost:8000/api/v1/search \
  -H "Content-Type: application/json" \
  -d '{"input_type": "inn", "value": "7712345678"}'
```

### Swagger UI

Документация API доступна по адресу: http://localhost:8000/docs

## Установка

Требования: Python 3.14+, [ODBC Driver 17 for SQL Server](https://learn.microsoft.com/sql/connect/odbc/download-odbc-driver-for-sql-server) (только для PostgreSQL).

```bash
# 1. Клонировать репозиторий
git clone https://github.com/fraq1/egrul-nalog-parser.git
cd egrul-nalog-parser

# 2. Установить зависимости
uv sync --dev

# 3. Установить браузер для playwright (нужен только для fallback-сценария)
playwright install chromium
```

## Запуск

### Локально

```bash
# Запустить сервис
uv run python main.py
```

Сервис будет доступен по адресу: http://localhost:8000

### Docker

```bash
# Собрать и запустить сервис + PostgreSQL
docker-compose up --build

# Остановить
docker-compose down

# Остановить и удалить данные БД
docker-compose down -v
```

## Конфигурация

Переменные окружения:

| Переменная | Назначение | Значение по умолчанию |
|---|---|---|
| `DB_TYPE` | Тип базы данных: `sqlite` (по умолчанию) или `postgresql` | `sqlite` |
| `EGRUL_DATABASE_URL` | Строка подключения к БД | `sqlite:///./egrul_nalog.db` |

**Пример для PostgreSQL:**

```bash
# .env
DB_TYPE=postgresql
EGRUL_DATABASE_URL=postgresql+psycopg2://postgres:postgres@localhost:5432/egrul_nalog
```

Кэш хранится в таблице `egrul_company_cache`. TTL кэша — 24 часа (константа `CACHE_TTL_SECONDS` в `app/egrul_nalog/config.py`).

## Запуск тестов

```bash
uv run pytest -v
```

Тесты полностью изолированы: сеть (`egrul.nalog.ru`) и подключение к БД замоканы через `unittest.mock`, поэтому набор проходит в любом окружении без реального доступа к сайту или базе данных.

## Известные ограничения

- **Playwright-fallback заблокирован антибот-защитой сайта и не работает без VPN/RU-IP.** При этом `requests`-путь (прямой POST на внутренний API) работает стабильно.
- **`address` всегда `null`** — полного адреса нет в ответе внутреннего API, только регион (в `extra.rn`). Адрес есть только в выписке по конкретной организации, которую парсер не запрашивает.
- **`exact_search=True` по умолчанию.** Поиск по названию работает как точное совпадение (используется параметр `nameEq=on`).
- **Интеграция с Celery-оркестратором не реализована** — `parse()` генерирует `task_id` самостоятельно (`uuid.uuid4()`).
- **Playwright-fallback синхронный** (`sync_playwright`) и запускает браузер на каждый вызов; для высоконагруженного использования потребуется пул браузеров/страниц.
