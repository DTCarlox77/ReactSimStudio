"""
Expone la ventana principal del paquete `ui.window`.

La interfaz completa se descompone en varios mixins y módulos auxiliares, pero
quien use el paquete desde fuera solo necesita importar `MainWindow`.
"""

from batch.ui.window.core import MainWindow

__all__ = ["MainWindow"]
