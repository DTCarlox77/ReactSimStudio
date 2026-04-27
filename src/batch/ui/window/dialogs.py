from __future__ import annotations

"""
Contiene diálogos auxiliares de la interfaz principal.

Actualmente este módulo se concentra en el visor ampliado de gráficas, que
permite inspección visual más cómoda, zoom con la barra de Matplotlib y lectura
de puntos cercanos sobre cada serie.
"""

import math

import numpy as np
from matplotlib.backends.backend_qtagg import (
    FigureCanvasQTAgg as FigureCanvas,
    NavigationToolbar2QT,
)
from matplotlib.figure import Figure
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QDialog, QLabel, QVBoxLayout

from batch.ui.theme import PLOT_COLORS
from batch.ui.window.components import PlotPayload, draw_plot_payload


class PlotViewerDialog(QDialog):
    def __init__(self, payload: PlotPayload, parent=None) -> None:
        """Construye el visor ampliado a partir del contenido de una gráfica."""
        super().__init__(parent)
        self._payload = payload
        self._annotation = None
        self._marker = None
        self._animation_progress = 0.0
        self._animation_timer = QTimer(self)
        self._animation_timer.setInterval(24)
        self._animation_timer.timeout.connect(self._advance_animation)
        self.setWindowTitle(f"{payload.title} - Vista ampliada")
        self.resize(1160, 760)
        self.setModal(False)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)

        title_label = QLabel(payload.title)
        title_label.setObjectName("sectionTitle")
        note_label = QLabel(
            (payload.note + " ").strip()
            + "Usa la barra para zoom y haz clic sobre la curva para leer el punto mas cercano."
        )
        note_label.setObjectName("sectionSubtitle")
        note_label.setWordWrap(True)

        self.figure = Figure(figsize=(11.2, 7.0), tight_layout=True, facecolor="#ffffff")
        self.canvas = FigureCanvas(self.figure)
        self.toolbar = NavigationToolbar2QT(self.canvas, self)
        self.toolbar.setMovable(False)
        self.status_label = QLabel("Sin punto seleccionado.")
        self.status_label.setObjectName("viewerHint")

        layout.addWidget(title_label)
        layout.addWidget(note_label)
        layout.addWidget(self.toolbar)
        layout.addWidget(self.canvas, 1)
        layout.addWidget(self.status_label)

        self._draw_plot(progress=0.14)
        self.canvas.mpl_connect("button_press_event", self._handle_plot_click)
        self._start_animation()

    def _draw_plot(self, progress: float = 1.0) -> None:
        """Redibuja la figura respetando el progreso de la animación inicial."""
        self.figure.clear()
        axis = self.figure.add_subplot(111)
        draw_plot_payload(axis, self._payload, progress=progress)

        self._annotation = axis.annotate(
            "",
            xy=(0.0, 0.0),
            xytext=(14, 14),
            textcoords="offset points",
            bbox={"boxstyle": "round,pad=0.3", "fc": "#ffffff", "ec": "#cbd2d9", "alpha": 0.96},
            arrowprops={"arrowstyle": "->", "color": "#52606d"},
        )
        self._annotation.set_visible(False)
        self.canvas.draw_idle()

    def _start_animation(self) -> None:
        """Inicia la revelación progresiva de la curva al abrir el diálogo."""
        if len(self._payload.x_values) < 3:
            self._draw_plot(progress=1.0)
            return
        self._animation_progress = 0.14
        self._animation_timer.start()

    def _advance_animation(self) -> None:
        """Avanza la animación de apertura hasta mostrar la gráfica completa."""
        self._animation_progress = min(1.0, self._animation_progress + 0.10)
        self._draw_plot(progress=self._animation_progress)
        if self._animation_progress >= 1.0:
            self._animation_timer.stop()

    def _handle_plot_click(self, event) -> None:
        """Busca y marca el punto más cercano a la posición clicada."""
        if event.button != 1 or event.inaxes is None:
            return
        if event.xdata is None or event.ydata is None:
            return

        x_values = np.asarray(self._payload.x_values, dtype=float)
        if x_values.size == 0:
            return

        x_span = max(float(np.max(x_values) - np.min(x_values)), 1.0)
        best_point = None
        best_score = math.inf

        # Se evalúa una distancia normalizada para que la selección responda
        # bien aunque las magnitudes de x y de y sean muy distintas.
        for index, (label, raw_values) in enumerate(self._payload.series.items()):
            y_values = np.asarray(raw_values, dtype=float)
            if y_values.size != x_values.size or y_values.size == 0:
                continue
            point_index = int(np.argmin(np.abs(x_values - float(event.xdata))))
            x_value = float(x_values[point_index])
            y_value = float(y_values[point_index])
            y_span = max(float(np.max(y_values) - np.min(y_values)), 1.0)
            score = ((x_value - float(event.xdata)) / x_span) ** 2 + (
                (y_value - float(event.ydata)) / y_span
            ) ** 2
            if score < best_score:
                best_score = score
                best_point = (
                    label,
                    x_value,
                    y_value,
                    PLOT_COLORS[index % len(PLOT_COLORS)],
                    event.inaxes,
                )

        if best_point is None:
            return

        label, x_value, y_value, color, axis = best_point
        if self._marker is not None:
            self._marker.remove()
        self._marker = axis.scatter(
            [x_value],
            [y_value],
            s=44,
            color=color,
            edgecolor="#ffffff",
            linewidth=0.9,
            zorder=6,
        )
        self._annotation.xy = (x_value, y_value)
        self._annotation.set_text(f"{label}\nx = {x_value:.6g}\ny = {y_value:.6g}")
        self._annotation.set_visible(True)
        self.status_label.setText(
            f"Punto seleccionado -> {label}: x = {x_value:.6g}, y = {y_value:.6g}"
        )
        self.canvas.draw_idle()
