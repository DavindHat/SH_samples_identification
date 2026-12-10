"""Инициализация приложения Huey.

Бэкенд выбирается из AppSettings: sqlite (файл SH_QUEUE_DB) или redis (SH_REDIS_URL).
Модуль импортируется и GUI-процессом (только отправка задач), и процессом воркера.
"""
from __future__ import annotations

import logging

from huey import SqliteHuey

from ..settings import get_settings

logger = logging.getLogger(__name__)

_huey = None


def get_huey():
    """Возвращает singleton приложения Huey для текущего процесса."""
    global _huey
    if _huey is None:
        s = get_settings()
        name = "sh_analyzer"
        if s.queue_backend == "redis":
            try:
                from huey import RedisHuey

                _huey = RedisHuey(name, url=s.redis_url)
                logger.info("Huey: redis backend (%s)", s.redis_url)
            except Exception as e:  # noqa: BLE001
                logger.warning("Huey: redis недоступен (%s), переходим на sqlite", e)
                _huey = SqliteHuey(name, filename=str(s.queue_db))
        else:
            _huey = SqliteHuey(name, filename=str(s.queue_db))
            logger.info("Huey: sqlite backend (%s)", s.queue_db)
    return _huey


def reset_huey() -> None:
    """Сброс singleton (для тестов / смены настроек)."""
    global _huey
    _huey = None


def huey_info() -> dict:
    """Краткая информация об очереди для статус-бара GUI."""
    s = get_settings()
    info = {"backend": s.queue_backend, "location": str(s.queue_db)}
    if s.queue_backend == "redis":
        info["location"] = s.redis_url
    return info
