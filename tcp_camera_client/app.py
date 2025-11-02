from __future__ import annotations

import logging
import sys
from typing import Optional

from PyQt5.QtWidgets import QApplication

from .settings import AppSettings
from .ui.main_window import MainWindow


def create_application(argv: Optional[list[str]] = None) -> tuple[QApplication, MainWindow]:
    """Instantiate QApplication and the main window using persisted settings."""

    logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")

    app = QApplication(argv or sys.argv)
    settings = AppSettings.load()
    window = MainWindow(settings)
    window.resize(1920, 1440)
    window.show()
    return app, window


def main(argv: Optional[list[str]] = None) -> int:
    app, _window = create_application(argv)
    return app.exec_()


if __name__ == "__main__":
    sys.exit(main())
