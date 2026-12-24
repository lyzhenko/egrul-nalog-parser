from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, Index, create_engine, func
from sqlalchemy.orm import Mapped, declarative_base, mapped_column, sessionmaker

from app.egrul_nalog.config import DATABASE_URL

Base = declarative_base()


class EgrulCompanyCache(Base):
    """Кэш результатов поиска по ЕГРЮЛ"""

    __tablename__ = "egrul_company_cache"
    __table_args__ = (Index("ix_egrul_company_cache_input_type_query_value", "input_type", "query_value"),)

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


engine = create_engine(DATABASE_URL, future=True)
SessionLocal = sessionmaker(bind=engine, future=True, expire_on_commit=False)


def init_db() -> None:
    """Создаёт таблицы в БД (для SQLite)."""
    Base.metadata.create_all(bind=engine)


# Автоматически создаём таблицы при импорте
init_db()
