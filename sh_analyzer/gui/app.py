"""Запуск приложения GUI."""
from __future__ import annotations

import sys


def run():
    """Создать QApplication, применить тёмную тему, показать главное окно."""
    from PySide6.QtWidgets import QApplication

    from .main_window import MainWindow
    from .theme import apply_dark_theme

    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("SH Analyzer")
    app.setOrganizationName("sh-analyzer")
    apply_dark_theme(app)

    win = MainWindow()
    win.show()
    return app, win


def main() -> int:
    app, _win = run()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
