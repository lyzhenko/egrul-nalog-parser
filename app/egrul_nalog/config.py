"""Конфигурация парсера egrul_nalog."""

import os

DB_TYPE = os.environ.get("DB_TYPE", "sqlite")  # sqlite | postgresql

if DB_TYPE == "postgresql":
    DATABASE_URL = os.environ.get(
        "EGRUL_DATABASE_URL",
        "postgresql+psycopg2://postgres:postgres@localhost:5432/egrul_nalog",
    )
else:
    # SQLite по умолчанию
    DATABASE_URL = os.environ.get(
        "EGRUL_DATABASE_URL",
        "sqlite:///./egrul_nalog.db",
    )

CACHE_TTL_SECONDS = 86400  # 24 часа
