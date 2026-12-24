"""Конфигурация парсера egrul_nalog.

Вынесен из models.py, чтобы парсер и модель не дублировали строку подключения.
"""

import os

DATABASE_URL = os.environ.get(
    "EGRUL_DATABASE_URL",
    "postgresql+psycopg2://postgres:postgres@localhost:5432/egrul_nalog",
)

CACHE_TTL_SECONDS = 86400  # 24 часа
