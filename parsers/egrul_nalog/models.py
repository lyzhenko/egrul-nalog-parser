import os
from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, Index, create_engine, func
from sqlalchemy.orm import Mapped, declarative_base, mapped_column, sessionmaker

Base = declarative_base()


class EgrulCompanyCache(Base):
    """Кэш результатов поиска по ЕГРЮЛ"""

    __tablename__ = "egrul_company_cache"
    __table_args__ = (
        Index("ix_egrul_company_cache_input_type_query_value", "input_type", "query_value"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    task_id: Mapped[str] = mapped_column(index=True)
    input_type: Mapped[str]
    query_value: Mapped[str]
    data: Mapped[dict[str, Any]] = mapped_column(JSON)
    from_cache: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

# Подключение к БД
# TODO: вынести конфигурацию БД в общий модуль оркестратора, когда парсер
# будет подключён к нему

DATABASE_URL = os.environ.get(
    "EGRUL_DATABASE_URL",
    "mssql+pyodbc://localhost/egrul_nalog?driver=ODBC+Driver+17+for+SQL+Server&trusted_connection=yes",
)

engine = create_engine(DATABASE_URL, future=True)
SessionLocal = sessionmaker(bind=engine, future=True, expire_on_commit=False)

# Схема таблицы создаётся миграциями
# так модуль можно импортировать и тестировать без живого подключения к MS SQL.