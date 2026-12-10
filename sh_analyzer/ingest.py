"""Слежение за папкой входящих сканов (inbox) и постановка новых файлов в очередь.

Используется скриптом ``scripts/run_watch.bat``: складываете сканы в
``SH_INBOX_DIR``, они автоматически ставятся в очередь Huey, а исходники
перемещаются в ``SH_ARCHIVE_DIR``.
"""
from __future__ import annotations

import shutil
import time
from pathlib import Path

from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer

from .contracts.config import Config
from .logging_conf import get_logger
from .settings import get_settings

logger = get_logger(__name__)

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp"}


class InboxHandler(FileSystemEventHandler):
    """Ставит новые изображения из inbox в очередь Huey."""

    def __init__(self, inbox: Path, archive: Path, cfg: Config | None, out_dir: Path):
        self.inbox = inbox
        self.archive = archive
        self.cfg = cfg
        self.out_dir = out_dir

    def on_created(self, event) -> None:  # noqa: D102
        if event.is_directory:
            return
        src = Path(event.src_path)
        if src.suffix.lower() not in IMAGE_EXTS:
            return
        # Ждём, пока файл полностью запишется (сканер/копирование).
        for _ in range(30):
            try:
                s1 = src.stat().st_size
                time.sleep(0.5)
                if src.stat().st_size == s1 and s1 > 0:
                    break
            except OSError:
                return
        try:
            from .queue.task import enqueue_scan

            tid = enqueue_scan(src, self.cfg, str(self.out_dir))
            dst = self.archive / src.name
            n = 1
            while dst.exists():
                dst = self.archive / f"{src.stem}_{n}{src.suffix}"
                n += 1
            shutil.move(str(src), str(dst))
            logger.info("Ingest: %s -> очередь (task=%s), архив: %s", src.name, tid, dst.name)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Ingest: ошибка обработки %s: %s", src, exc)


def run_watch(poll: float = 1.0) -> int:
    """Запустить наблюдатель за inbox; возвращает код завершения."""
    s = get_settings()
    s.ensure_dirs()
    cfg = None
    if s.config_path and Path(s.config_path).exists():
        cfg = Config.from_yaml(s.config_path)
    handler = InboxHandler(s.inbox_dir, s.archive_dir, cfg, Path(s.results_dir))
    observer = Observer()
    observer.schedule(handler, str(s.inbox_dir), recursive=False)
    observer.start()
    logger.info("Слежение за %s (архив: %s). Ctrl+C — остановка.", s.inbox_dir, s.archive_dir)
    try:
        while True:
            time.sleep(poll)
    except KeyboardInterrupt:
        pass
    finally:
        observer.stop()
        observer.join()
    return 0
