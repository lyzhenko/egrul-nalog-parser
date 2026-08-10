"""Логер парсера egrul_nalog.

Отдельный sink в директорию логов парсеров, компонент "parsers".
"""

from pathlib import Path
from typing import TYPE_CHECKING

from loguru import logger

if TYPE_CHECKING:
    from loguru import Logger

LOG_DIR = Path(__file__).resolve().parents[2] / "logs" / "parsers"

_sink_ids: dict[str, int] = {}


def _create_logger(component: str) -> "Logger":
    """Создаёт loguru, привязанный к отдельному файловому sinkу компонента."""
    LOG_DIR.mkdir(parents=True, exist_ok=True)

    if component not in _sink_ids:
        _sink_ids[component] = logger.add(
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
