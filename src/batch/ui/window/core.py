from __future__ import annotations

"""
Coordina la ventana principal de ReactSim y sus acciones globales.

Este módulo integra los distintos mixins de la interfaz: construcción visual,
gestión de campos, manejo de estado y ejecución de simulaciones. También
centraliza menús, apertura de documentación, sonidos y diálogos globales.
"""

import html

from PySide6.QtCore import QUrl, Qt
from PySide6.QtGui import QAction, QCloseEvent, QDesktopServices
from PySide6.QtWidgets import (
    QApplication,
    QLabel,
    QMainWindow,
    QMessageBox,
    QStatusBar,
    QWidget,
)

from batch.simulation.models import SimulationCase, SimulationInput, SimulationResult
from batch.ui.external_links import GITHUB_REPOSITORY_URL, USER_GUIDE_URL
from batch.ui.theme import APP_TITLE
from batch.ui.window.components import PlotPayload
from batch.ui.window.dialogs import PlotViewerDialog
from batch.ui.window.fields import MainWindowFieldMixin
from batch.ui.window.layout import MainWindowLayoutMixin
from batch.ui.window.simulation import MainWindowSimulationMixin
from batch.ui.window.state import MainWindowStateMixin

try:  # pragma: no cover - winsound solo existe en Windows
    import winsound
except ImportError:  # pragma: no cover
    winsound = None


class MainWindow(
    MainWindowLayoutMixin,
    MainWindowFieldMixin,
    MainWindowStateMixin,
    MainWindowSimulationMixin,
    QMainWindow,
):
    """Ventana principal que orquesta el uso completo de ReactSim."""

    def __init__(self) -> None:
        """Inicializa la ventana principal y deja cargado un caso de referencia."""
        super().__init__()
        self._field_labels: dict[str, QLabel] = {}
        self._field_widgets: dict[str, list[QWidget]] = {}
        self._field_runtime_help: dict[str, str] = {}
        self._plot_viewers: list[PlotViewerDialog] = []
        self._last_simulation_input: SimulationInput | None = None
        self._last_case: SimulationCase | None = None
        self._last_result: SimulationResult | None = None
        self._last_trace_text = ""
        self.setWindowTitle(APP_TITLE)
        self.resize(1560, 980)
        self.setMinimumSize(1360, 860)
        self.setStatusBar(QStatusBar(self))
        self.statusBar().showMessage("Listo para configurar un caso batch ideal.")

        self._create_actions()
        self._create_menu()
        self._build_ui()
        self._build_console_dock()

        # La ventana arranca con un benchmark ya cargado para que el usuario vea
        # desde el inicio un flujo completo de configuración y resultados.
        self._load_isothermal_benchmark()
        self._run_simulation(show_feedback=False)

    def _create_actions(self) -> None:
        """Define las acciones reutilizadas por la barra de menú y la ventana."""
        self.action_new = QAction("Nuevo caso", self)
        self.action_new.triggered.connect(self._reset_case)

        self.action_open_case = QAction("Abrir caso ReactSim...", self)
        self.action_open_case.triggered.connect(self._open_case_file_dialog)

        self.action_save_case = QAction("Guardar caso ReactSim...", self)
        self.action_save_case.triggered.connect(self._save_case_file_dialog)

        self.action_example = QAction("Benchmark Fogler isotérmico", self)
        self.action_example.triggered.connect(self._load_isothermal_benchmark)

        self.action_benchmark_zero_order = QAction("Benchmark orden cero", self)
        self.action_benchmark_zero_order.triggered.connect(
            lambda: self._load_benchmark_case("isotermico_orden_cero.reactsim")
        )

        self.action_benchmark_second_order = QAction("Benchmark segundo orden", self)
        self.action_benchmark_second_order.triggered.connect(
            lambda: self._load_benchmark_case("isotermico_segundo_orden.reactsim")
        )

        self.action_benchmark_adiabatic = QAction("Benchmark adiabático", self)
        self.action_benchmark_adiabatic.triggered.connect(
            lambda: self._load_benchmark_case("no_isotermico_adiabatico.reactsim")
        )

        self.action_benchmark_jacket = QAction("Benchmark con chaqueta", self)
        self.action_benchmark_jacket.triggered.connect(
            lambda: self._load_benchmark_case("no_isotermico_chaqueta.reactsim")
        )

        # Se conserva el nombre del atributo para mantener el mismo contrato
        # interno existente, aunque esta acción ahora apunte al benchmark Fogler.
        self.action_benchmark_jacket = QAction("Fogler - Ejemplo 9-1", self)
        self.action_benchmark_jacket.triggered.connect(
            lambda: self._load_benchmark_case("Fogler_Ejemplo_9-1.reactsim")
        )

        self.action_simulate = QAction("Simular", self)
        self.action_simulate.triggered.connect(self._run_simulation)

        self.action_export = QAction("Exportar caso simulado...", self)
        self.action_export.triggered.connect(self._export_current_case)

        self.action_console = QAction("Consola de cálculo", self)
        self.action_console.triggered.connect(self._show_calculation_console)

        self.action_docs = QAction("Abrir guía de usuario", self)
        self.action_docs.triggered.connect(self._open_user_guide)

        self.action_repository = QAction("Abrir repositorio en GitHub", self)
        self.action_repository.triggered.connect(self._open_repository)

        self.action_about = QAction("Acerca de", self)
        self.action_about.triggered.connect(self._show_about)

        self.action_exit = QAction("Salir", self)
        self.action_exit.triggered.connect(self.close)

    def _create_menu(self) -> None:
        """Construye la barra de menú agrupando acciones por responsabilidad."""
        file_menu = self.menuBar().addMenu("Archivo")
        file_menu.addAction(self.action_new)
        file_menu.addAction(self.action_open_case)
        file_menu.addAction(self.action_save_case)
        file_menu.addSeparator()
        file_menu.addAction(self.action_export)
        file_menu.addSeparator()
        file_menu.addAction(self.action_exit)

        simulation_menu = self.menuBar().addMenu("Simulación")
        benchmarks_menu = simulation_menu.addMenu("Benchmarks ReactSim")
        benchmarks_menu.addAction(self.action_example)
        benchmarks_menu.addAction(self.action_benchmark_zero_order)
        benchmarks_menu.addAction(self.action_benchmark_second_order)
        benchmarks_menu.addAction(self.action_benchmark_adiabatic)
        benchmarks_menu.addAction(self.action_benchmark_jacket)
        simulation_menu.addSeparator()
        simulation_menu.addAction(self.action_simulate)
        simulation_menu.addSeparator()
        simulation_menu.addAction(self.action_console)

        help_menu = self.menuBar().addMenu("Ayuda")
        help_menu.addAction(self.action_docs)
        help_menu.addAction(self.action_repository)
        help_menu.addSeparator()
        help_menu.addAction(self.action_about)

    def _build_console_dock(self) -> None:
        """Inicializa el panel de consola con un mensaje base informativo."""
        self._set_calculation_console(
            "La consola mostrará aquí la normalización, el modelo aplicado y los diagnósticos del solver.",
            level="info",
        )

    def _show_calculation_console(self) -> None:
        """Lleva al usuario directamente a la pestaña de terminal interna."""
        self.results_tabs.setCurrentIndex(self.console_tab_index)

    def _set_calculation_console(self, text: str, level: str = "info") -> None:
        """Actualiza la consola enriquecida según el nivel del mensaje."""
        palette = {
            "info": ("#102a43", "#f8fbff"),
            "success": ("#166534", "#f3fcf5"),
            "warning": ("#8a5b00", "#fff9e8"),
            "error": ("#b42318", "#fff5f5"),
        }
        foreground, background = palette.get(level, palette["info"])
        self.console_text.setProperty("consoleState", level)
        escaped = html.escape(text)
        self.console_text.setHtml(
            "<div style=\"background:{bg}; color:{fg};\">"
            "<pre style=\"margin:0; white-space:pre-wrap; font-family:Consolas; font-size:12px;\">{text}</pre>"
            "</div>".format(bg=background, fg=foreground, text=escaped)
        )
        self.console_text.verticalScrollBar().setValue(0)
        self.console_text.style().unpolish(self.console_text)
        self.console_text.style().polish(self.console_text)
        self.console_text.update()

    def _open_plot_viewer(self, payload: PlotPayload) -> None:
        """Abre una vista ampliada de la gráfica seleccionada."""
        dialog = PlotViewerDialog(payload, self)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        dialog.finished.connect(lambda _result, dialog=dialog: self._forget_plot_viewer(dialog))
        self._plot_viewers.append(dialog)
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()

    def _forget_plot_viewer(self, dialog: PlotViewerDialog) -> None:
        """Retira del registro los visores cerrados para no acumular referencias."""
        if dialog in self._plot_viewers:
            self._plot_viewers.remove(dialog)

    def _open_external_url(
        self,
        url: str,
        *,
        resource_name: str,
        empty_message: str,
    ) -> None:
        """Abre un recurso externo configurado mediante URL."""
        clean_url = url.strip()
        if not clean_url:
            QMessageBox.information(self, f"{resource_name.capitalize()} no configurado", empty_message)
            return

        qurl = QUrl.fromUserInput(clean_url)
        if not qurl.isValid() or not qurl.scheme():
            QMessageBox.warning(
                self,
                f"URL inválida para {resource_name}",
                f"La URL configurada para {resource_name} no es válida:\n{clean_url}",
            )
            return

        opened = QDesktopServices.openUrl(qurl)
        if not opened:
            QMessageBox.warning(
                self,
                f"No se pudo abrir {resource_name}",
                f"El sistema no pudo abrir la siguiente URL:\n{clean_url}",
            )

    def _open_user_guide(self) -> None:
        """Abre la guía de usuario desde la URL configurada."""
        self._open_external_url(
            USER_GUIDE_URL,
            resource_name="la guía de usuario",
            empty_message=(
                "La URL de la guía de usuario no está configurada. "
                "Edita el archivo batch/ui/external_links.py y asigna un valor a USER_GUIDE_URL."
            ),
        )

    def _open_repository(self) -> None:
        """Abre el repositorio público de ReactSim desde la URL configurada."""
        self._open_external_url(
            GITHUB_REPOSITORY_URL,
            resource_name="el repositorio",
            empty_message=(
                "La URL del repositorio no está configurada. "
                "Edita el archivo batch/ui/external_links.py y asigna un valor a GITHUB_REPOSITORY_URL."
            ),
        )

    def _play_error_sound(self) -> None:
        """Reproduce una señal sonora de error con soporte para Windows."""
        if winsound is not None:
            winsound.MessageBeep(winsound.MB_ICONHAND)
            return
        QApplication.beep()

    def _play_success_sound(self) -> None:
        """Reproduce una señal sonora de confirmación."""
        if winsound is not None:
            winsound.MessageBeep(winsound.MB_ICONASTERISK)
            return
        QApplication.beep()

    def closeEvent(self, event: QCloseEvent) -> None:
        """Solicita confirmación antes de cerrar la aplicación."""
        dialog = QMessageBox(self)
        dialog.setIcon(QMessageBox.Icon.Question)
        dialog.setWindowTitle("Salir de ReactSim")
        dialog.setText("Seguro de que deseas salir")
        confirm_button = dialog.addButton("Confirmar", QMessageBox.ButtonRole.AcceptRole)
        cancel_button = dialog.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
        dialog.setDefaultButton(cancel_button)
        dialog.setEscapeButton(cancel_button)
        dialog.exec()
        if dialog.clickedButton() is confirm_button:
            event.accept()
            return
        event.ignore()
