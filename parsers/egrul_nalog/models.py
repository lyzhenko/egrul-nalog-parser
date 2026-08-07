from sqlalchemy import Boolean, Column, DateTime, Index, Integer, JSON, String, func
from sqlalchemy.orm import declarative_base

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