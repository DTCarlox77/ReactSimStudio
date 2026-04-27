from __future__ import annotations

"""
Reúne componentes visuales reutilizables para la ventana principal.

Aquí se definen las tarjetas de sección, las métricas y los contenedores de
gráficas, junto con los objetos ligeros que transportan marcadores, líneas de
referencia y el contenido necesario para redibujar una figura.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Literal

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QFrame, QLabel, QSizePolicy, QVBoxLayout, QWidget

from batch.ui.theme import PLOT_COLORS, PRIMARY_COLOR


@dataclass(slots=True)
class PlotMarker:
    """Marcador puntual que se dibuja sobre una gráfica de resultados."""

    x: float
    y: float
    label: str = ""
    annotation: str = ""
    color: str = PRIMARY_COLOR


@dataclass(slots=True)
class PlotReferenceLine:
    """Línea de referencia vertical u horizontal para enriquecer una gráfica."""

    orientation: Literal["vertical", "horizontal"]
    value: float
    label: str = ""
    color: str = PRIMARY_COLOR
    linestyle: str = "--"


@dataclass(slots=True)
class PlotPayload:
    """Contrato de datos necesario para renderizar o reabrir una gráfica."""

    title: str
    x_values: list[float]
    series: dict[str, list[float]]
    xlabel: str
    ylabel: str
    note: str = ""
    markers: list[PlotMarker] = field(default_factory=list)
    reference_lines: list[PlotReferenceLine] = field(default_factory=list)


def style_plot_axis(axis) -> None:
    """Aplica el estilo visual común de ReactSim a un eje de Matplotlib."""
    axis.set_facecolor("#ffffff")
    axis.grid(True, color="#d9e2ec", alpha=0.9, linewidth=0.8)
    axis.spines["top"].set_visible(False)
    axis.spines["right"].set_visible(False)
    axis.spines["left"].set_color("#9aa5b1")
    axis.spines["bottom"].set_color("#9aa5b1")
    axis.tick_params(colors="#334e68", labelsize=9)
    axis.xaxis.label.set_color("#243b53")
    axis.yaxis.label.set_color("#243b53")


def draw_plot_payload(
    axis,
    payload: PlotPayload,
    progress: float = 1.0,
    annotate_markers: bool = True,
) -> None:
    """Dibuja una gráfica completa a partir del `PlotPayload` recibido."""
    style_plot_axis(axis)
    axis.set_xlabel(payload.xlabel)
    axis.set_ylabel(payload.ylabel)

    x_values = list(payload.x_values)
    if not x_values:
        return

    clamped_progress = max(0.0, min(progress, 1.0))
    if clamped_progress >= 1.0:
        point_count = len(x_values)
    else:
        # La animación de apertura revela progresivamente la curva sin alterar
        # el contenido matemático; solo recorta la cantidad de puntos visibles.
        point_count = max(2, math.ceil(clamped_progress * len(x_values)))
        point_count = min(point_count, len(x_values))

    visible_x = x_values[:point_count]
    visible_x_max = visible_x[-1]
    overlay_labels = False

    for index, (label, y_values) in enumerate(payload.series.items()):
        axis.plot(
            visible_x,
            list(y_values[:point_count]),
            label=label,
            linewidth=2.4,
            color=PLOT_COLORS[index % len(PLOT_COLORS)],
        )

    for reference_line in payload.reference_lines:
        reference_label = reference_line.label or None
        if reference_line.orientation == "vertical":
            axis.axvline(
                reference_line.value,
                color=reference_line.color,
                linestyle=reference_line.linestyle,
                linewidth=1.5,
                alpha=0.95,
                label=reference_label,
            )
        else:
            axis.axhline(
                reference_line.value,
                color=reference_line.color,
                linestyle=reference_line.linestyle,
                linewidth=1.5,
                alpha=0.95,
                label=reference_label,
            )
        overlay_labels = overlay_labels or bool(reference_label)

    for marker in payload.markers:
        if clamped_progress < 1.0 and marker.x > visible_x_max:
            continue
        axis.scatter(
            [marker.x],
            [marker.y],
            s=46,
            color=marker.color,
            edgecolor="#ffffff",
            linewidth=0.9,
            zorder=6,
        )
        marker_text = marker.annotation or marker.label
        if annotate_markers and marker_text:
            axis.annotate(
                marker_text,
                xy=(marker.x, marker.y),
                xytext=(10, 10),
                textcoords="offset points",
                fontsize=8.6,
                color="#1f2937",
                bbox={
                    "boxstyle": "round,pad=0.26",
                    "fc": "#ffffff",
                    "ec": "#cbd5e1",
                    "alpha": 0.97,
                },
                arrowprops={"arrowstyle": "->", "color": "#64748b"},
            )

    if len(payload.series) > 1 or overlay_labels:
        axis.legend(frameon=False, loc="best")


class SectionCard(QFrame):
    def __init__(self, title: str, subtitle: str = "") -> None:
        """Tarjeta base para agrupar controles y contenido relacionado."""
        super().__init__()
        self.setObjectName("sectionCard")
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(14, 12, 14, 12)
        self._layout.setSpacing(6)
        self._layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        title_label = QLabel(title)
        title_label.setObjectName("sectionTitle")
        title_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        title_label.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        self._layout.addWidget(title_label)

        if subtitle:
            subtitle_label = QLabel(subtitle)
            subtitle_label.setObjectName("sectionSubtitle")
            subtitle_label.setWordWrap(True)
            subtitle_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
            subtitle_label.setSizePolicy(
                QSizePolicy.Policy.Preferred,
                QSizePolicy.Policy.Maximum,
            )
            self._layout.addWidget(subtitle_label)

        body_container = QWidget()
        self._body = QVBoxLayout(body_container)
        self._body.setContentsMargins(0, 2, 0, 0)
        self._body.setSpacing(8)
        self._body.setAlignment(Qt.AlignmentFlag.AlignTop)
        self._layout.addWidget(body_container, 1)

    @property
    def body(self) -> QVBoxLayout:
        return self._body


class MetricCard(QFrame):
    def __init__(self, title: str) -> None:
        """Tarjeta compacta para mostrar un valor principal y una nota corta."""
        super().__init__()
        self.setObjectName("metricCard")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(5)

        self.title_label = QLabel(title)
        self.title_label.setObjectName("metricTitle")
        self.value_label = QLabel("--")
        self.value_label.setObjectName("metricValue")
        self.note_label = QLabel("Esperando simulación")
        self.note_label.setObjectName("metricNote")
        self.note_label.setWordWrap(True)

        layout.addWidget(self.title_label)
        layout.addWidget(self.value_label)
        layout.addWidget(self.note_label)

    def set_metric(self, value: str, note: str) -> None:
        """Actualiza el valor y la observación mostrados por la tarjeta."""
        self.value_label.setText(value)
        self.note_label.setText(note)


class PlotCard(QFrame):
    def __init__(
        self,
        title: str,
        click_handler: Callable[[PlotPayload], None] | None = None,
    ) -> None:
        """Contenedor visual de una gráfica con título, nota y lienzo interactivo."""
        super().__init__()
        self.setObjectName("plotCard")
        self._payload: PlotPayload | None = None
        self._click_handler = click_handler
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        self.title_label = QLabel(title)
        self.title_label.setObjectName("sectionTitle")
        self.title_label.setFont(QFont("Segoe UI", 11, QFont.Weight.DemiBold))
        self.note_label = QLabel("Sin datos todavía")
        self.note_label.setObjectName("sectionSubtitle")

        self.figure = Figure(figsize=(8.6, 5.6), tight_layout=True, facecolor="#ffffff")
        self.canvas = FigureCanvas(self.figure)
        self.canvas.setCursor(
            Qt.CursorShape.PointingHandCursor
            if click_handler is not None
            else Qt.CursorShape.ArrowCursor
        )
        self.canvas.mpl_connect("button_press_event", self._handle_click)

        layout.addWidget(self.title_label)
        layout.addWidget(self.note_label)
        layout.addWidget(self.canvas)

    def plot_series(
        self,
        x_values: list[float],
        series: dict[str, list[float]],
        xlabel: str,
        ylabel: str,
        note: str = "",
        markers: list[PlotMarker] | None = None,
        reference_lines: list[PlotReferenceLine] | None = None,
    ) -> None:
        """Carga datos numéricos en la tarjeta y redibuja la figura."""
        self._payload = PlotPayload(
            title=self.title_label.text(),
            x_values=list(x_values),
            series={label: list(y_values) for label, y_values in series.items()},
            xlabel=xlabel,
            ylabel=ylabel,
            note=note,
            markers=list(markers or []),
            reference_lines=list(reference_lines or []),
        )
        hint = "Haz clic en la gráfica para abrir una vista ampliada."
        self.note_label.setText(f"{note} {hint}".strip())
        self.figure.clear()
        axis = self.figure.add_subplot(111)
        draw_plot_payload(axis, self._payload)
        self.canvas.draw_idle()

    def show_message(self, message: str) -> None:
        """Muestra un texto sustituyendo temporalmente la gráfica."""
        self._payload = None
        self.note_label.setText(message)
        self.figure.clear()
        axis = self.figure.add_subplot(111)
        axis.axis("off")
        axis.text(
            0.5,
            0.5,
            message,
            ha="center",
            va="center",
            wrap=True,
            fontsize=11,
            color="#60717c",
        )
        self.canvas.draw_idle()

    @property
    def payload(self) -> PlotPayload | None:
        """Expone el contenido actual para exportación o vista ampliada."""
        return self._payload

    def _handle_click(self, event) -> None:
        """Delegó la apertura ampliada cuando existe un payload válido."""
        if event.button != 1 or self._payload is None or self._click_handler is None:
            return
        self._click_handler(self._payload)
