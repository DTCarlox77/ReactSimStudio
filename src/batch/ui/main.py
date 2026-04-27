from __future__ import annotations

import sys
import time
import ctypes

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from batch.ui.main_window import MainWindow
from batch.ui.splash import SplashScreen
from batch.ui.theme import APP_ICON_PATH, APP_STYLESHEET, APP_TITLE


def main() -> int:
    if sys.platform == "win32":
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            "reactsim.batchreactorstudio"
        )

    app = QApplication(sys.argv)
    app.setApplicationName(APP_TITLE)

    icon = QIcon(str(APP_ICON_PATH))
    app.setWindowIcon(icon)

    app.setStyle("Fusion")
    app.setStyleSheet(APP_STYLESHEET)

    splash = SplashScreen()
    splash.setWindowIcon(icon)
    splash.show_centered()
    splash.set_progress(14, "Cargando recursos visuales...")
    app.processEvents()
    time.sleep(0.08)

    splash.set_progress(36, "Preparando entorno de simulación...")
    app.processEvents()
    time.sleep(0.08)

    splash.set_progress(62, "Construyendo la interfaz principal...")
    app.processEvents()
    window = MainWindow()
    window.setWindowIcon(icon)

    splash.set_progress(100, "ReactSim listo.")
    app.processEvents()
    time.sleep(0.12)
    splash.close()
    
    window.showMaximized()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
