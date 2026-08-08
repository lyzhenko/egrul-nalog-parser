import os

from sqlalchemy import Boolean, Column, DateTime, Index, Integer, JSON, String, create_engine, func
from sqlalchemy.orm import declarative_base, sessionmaker

Base = declarative_base()


class EgrulCompanyCache(Base):
    __tablename__ = "egrul_company_cache"
    __table_args__ = (
        Index("ix_egrul_company_cache_input_type_query_value", "input_type", "query_value"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    task_id = Column(String, nullable=False, index=True)
    input_type = Column(String, nullable=False)
    query_value = Column(String, nullable=False)
    data = Column(JSON, nullable=False)
    from_cache = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())


# ---------------------------------------------------------------------------
# Подключение к БД
# ---------------------------------------------------------------------------
# TODO: вынести конфигурацию БД в общий модуль оркестратора, когда парсер
# будет подключён к нему (сейчас парсер управляет своим хранилищем сам).

DATABASE_URL = os.environ.get("EGRUL_DATABASE_URL", "sqlite:///egrul_nalog.db")

engine = create_engine(DATABASE_URL, future=True)
SessionLocal = sessionmaker(bind=engine, future=True, expire_on_commit=False)

Base.metadata.create_all(engine)