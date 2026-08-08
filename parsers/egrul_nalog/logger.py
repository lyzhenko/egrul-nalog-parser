"""Логер парсера egrul_nalog.

Отдельный sink в директорию логов парсеров, компонент — "parsers".
"""

from pathlib import Path

from loguru import logger

LOG_DIR = Path(__file__).resolve().parents[2] / "logs" / "parsers"


def _create_logger(component: str):
    """Создаёт loguru-логер, привязанный к отдельному файловому sink'у компонента."""
    LOG_DIR.mkdir(parents=True, exist_ok=True)

    logger.add(
        LOG_DIR / f"{component}.log",
        filter=lambda record: record["extra"].get("component") == component,
        rotation="10 MB",
        retention="14 days",
        level="DEBUG",
        enqueue=True,
        backtrace=True,
        diagnose=False,
    )

    return logger.bind(component=component)


parser_log = _create_logger("parsers")
