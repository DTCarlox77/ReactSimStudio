from __future__ import annotations

"""
Centraliza la gestión visual y semántica de los campos de entrada de la GUI.

Este módulo mantiene el registro de widgets, sus ayudas contextuales y sus
estados de validación. Su objetivo es que la interfaz trate los errores y la
habilitación de controles de forma consistente sin duplicar lógica.
"""

from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QSpinBox,
    QTableWidget,
    QTextEdit,
    QWidget,
)


FIELD_HELP_TEXTS = {
    "case_title": "Nombre descriptivo del caso. Se usa en el resumen, la exportación del reporte y la trazabilidad del ejercicio.",
    "thermal_mode": "Selecciona si el problema es isotérmico, adiabático o con chaqueta. Esto define si se resuelve solo materia o materia mas energía.",
    "solver_strategy": "Permite dejar que ReactSim elija el integrador o fijarlo manualmente según el tipo de problema.",
    "solver_method": "Método numérico usado solo cuando la estrategia es manual. Se emplea para integrar el sistema de ecuaciones diferenciales.",
    "reference_species": "Especie con la que se calcula la conversión. Por defecto ReactSim usa el reactivo limitante.",
    "volume": "Volumen inicial del reactor batch. Se usa en la normalización y en el balance de energía del caso.",
    "temperature": "Temperatura inicial del sistema reaccionante. En isotérmico se mantiene fija y en no isotérmico define la condición inicial de energía.",
    "t_start": "Tiempo inicial de integración. Sirve para construir el intervalo del problema de valor inicial.",
    "t_end": "Tiempo final de integración. Determina hasta donde se calcula la reacción.",
    "output_points": "Cantidad de puntos de salida almacenados para gráficas, tabla y exportación del caso.",
    "table_output_rows": "Cantidad de filas visibles en la tabla de resultados. Este valor no cambia la integración; solo el muestreo mostrado en pantalla.",
    "rtol": "Tolerancia relativa del solver. Controla la precisión numérica comparando el error relativo permitido.",
    "atol": "Tolerancia absoluta del solver. Controla la precisión numérica cuando las variables toman valores pequeños.",
    "species_table": "Tabla de especies del sistema. Aquí defines nombre, coeficiente estequiométrico y concentración inicial de cada componente.",
    "kinetics_mode": "Escoge entre ley de potencia guiada o expresión personalizada para definir la velocidad de reacción.",
    "k": "Constante cinética global cuando no se usa Arrhenius. Se usa directamente en la ley de potencia.",
    "k0": "Factor preexponencial de Arrhenius. Se combina con Ea y la temperatura para calcular k(T).",
    "ea": "Energía de activación de Arrhenius. Controla la sensibilidad térmica de la constante de velocidad.",
    "orders_table": "Ordenes aparentes por especie en la ley de potencia. Definen como cambia la velocidad con cada concentración.",
    "custom_expression": "Expresión segura para la velocidad r(t) en SI interno. ReactSim la evalua con las especies, el tiempo y la temperatura del caso.",
    "delta_h": "Calor de reacción por mol. Se usa para calcular el término de generación de calor en energía.",
    "density": "Densidad del medio reaccionante. Participa en la inercia térmica del sistema rho*Cp*V.",
    "heat_capacity": "Calor específico del medio. Junto con la densidad determina la capacidad térmica del reactor.",
    "max_permissible_temperature": "Temperatura máxima permisible del reactor. Si se define, ReactSim verificará si el perfil térmico la supera y avisará si el diseño no cumple ese criterio.",
    "u": "Coeficiente global de transferencia de calor. Solo se usa en modo con chaqueta.",
    "area": "área de transferencia de calor entre reactor y chaqueta. Solo se usa en modo con chaqueta.",
    "jacket_temperature": "Temperatura constante de la chaqueta. Se usa para el término UA(T - Tc) del balance de energía.",
}


class MainWindowFieldMixin:
    def _field_help_text(self, field_id: str) -> str:
        """Obtiene el texto de ayuda actual de un campo, incluyendo ayudas dinámicas."""
        runtime_help = getattr(self, "_field_runtime_help", {}).get(field_id)
        return runtime_help or FIELD_HELP_TEXTS.get(field_id, "")

    def _make_field_label(self, field_id: str, text: str) -> QLabel:
        """Crea la etiqueta de un campo y la registra para validación visual."""
        label = QLabel(text)
        label.setProperty("fieldState", "normal")
        label.setToolTip(self._field_help_text(field_id))
        self._field_labels[field_id] = label
        return label

    def _register_field_widgets(self, field_id: str, *widgets: QWidget) -> None:
        """Asocia uno o varios widgets a un identificador lógico de campo."""
        registered: list[QWidget] = []
        help_text = self._field_help_text(field_id)
        for widget in widgets:
            if widget is None:
                continue
            widget.setProperty("validationState", "normal")
            widget.setToolTip(help_text)
            self._wire_field_reset(widget, field_id)
            registered.append(widget)
        self._field_widgets[field_id] = registered

    def _wire_field_reset(self, widget: QWidget, field_id: str) -> None:
        """Conecta cambios del widget para limpiar errores cuando el usuario edita."""
        if isinstance(widget, QLineEdit):
            widget.textChanged.connect(
                lambda _text, field_id=field_id: self._clear_field_state(field_id)
            )
        elif isinstance(widget, (QPlainTextEdit, QTextEdit)):
            widget.textChanged.connect(lambda field_id=field_id: self._clear_field_state(field_id))
        elif isinstance(widget, QComboBox):
            widget.currentIndexChanged.connect(
                lambda _index, field_id=field_id: self._clear_field_state(field_id)
            )
        elif isinstance(widget, QSpinBox):
            widget.valueChanged.connect(
                lambda _value, field_id=field_id: self._clear_field_state(field_id)
            )
        elif isinstance(widget, QCheckBox):
            widget.toggled.connect(
                lambda _checked, field_id=field_id: self._clear_field_state(field_id)
            )
        elif isinstance(widget, QTableWidget):
            widget.itemChanged.connect(
                lambda _item, field_id=field_id: self._clear_field_state(field_id)
            )

    def _refresh_widget_style(self, widget: QWidget) -> None:
        """Fuerza el reaplicado de estilos después de cambiar propiedades visuales."""
        widget.style().unpolish(widget)
        widget.style().polish(widget)
        widget.update()

    def _set_label_state(self, field_id: str, state: str, message: str = "") -> None:
        """Actualiza el estado visual de la etiqueta asociada a un campo."""
        label = self._field_labels.get(field_id)
        if label is None:
            return
        font = QFont(label.font())
        font.setUnderline(state == "invalid")
        label.setFont(font)
        label.setProperty("fieldState", state)
        label.setToolTip(message if state == "invalid" else self._field_help_text(field_id))
        self._refresh_widget_style(label)

    def _set_widget_state(self, widget: QWidget, state: str, message: str = "") -> None:
        """Actualiza el estado visual y el tooltip de un widget concreto."""
        widget.setProperty("validationState", state)
        field_id = next(
            (current_field for current_field, widgets in self._field_widgets.items() if widget in widgets),
            None,
        )
        widget.setToolTip(
            message if state == "invalid" else self._field_help_text(field_id or "")
        )
        self._refresh_widget_style(widget)

    def _set_field_help_text(self, field_id: str, text: str) -> None:
        """Actualiza la ayuda contextual de un campo y la propaga a sus widgets."""
        self._field_runtime_help[field_id] = text

        label = self._field_labels.get(field_id)
        if label is not None and label.property("fieldState") != "invalid":
            label.setToolTip(text)

        for widget in self._field_widgets.get(field_id, []):
            if widget.property("validationState") != "invalid":
                widget.setToolTip(text)

    def _is_field_enabled(self, field_id: str) -> bool:
        """Indica si al menos un widget asociado al campo esta habilitado."""
        widgets = self._field_widgets.get(field_id, [])
        return any(widget.isEnabled() for widget in widgets) if widgets else True

    def _clear_field_state(self, field_id: str) -> None:
        """Limpia el estado de error del campo y restaura su apariencia base."""
        label_state = "normal" if self._is_field_enabled(field_id) else "disabled"
        self._set_label_state(field_id, label_state)
        for widget in self._field_widgets.get(field_id, []):
            self._set_widget_state(widget, "normal")

    def _clear_validation_state(self) -> None:
        """Limpia los estados de validación de todos los campos registrados."""
        field_ids = set(self._field_labels) | set(self._field_widgets)
        for field_id in field_ids:
            self._clear_field_state(field_id)

    def _set_field_enabled(self, field_id: str, enabled: bool) -> None:
        """Habilita o deshabilita un campo completo y sincroniza su apariencia."""
        for widget in self._field_widgets.get(field_id, []):
            widget.setEnabled(enabled)
            self._set_widget_state(widget, "normal")
        self._set_label_state(field_id, "normal" if enabled else "disabled")

    def _mark_field_invalid(self, field_id: str, message: str) -> None:
        """Marca un campo como inválido y conserva el mensaje asociado."""
        self._set_label_state(field_id, "invalid", message)
        for widget in self._field_widgets.get(field_id, []):
            self._set_widget_state(widget, "invalid", message)

    def _wrap_with_unit(self, field: QWidget, unit_combo: QComboBox) -> QWidget:
        """Agrupa un campo numérico con su selector de unidades."""
        container = QWidget()
        layout = QHBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        layout.addWidget(field, 1)
        layout.addWidget(unit_combo)
        return container

    def _combo_items(self, combo: QComboBox) -> list[str]:
        """Extrae todos los textos visibles de un combo para reutilizarlos."""
        return [combo.itemText(index) for index in range(combo.count())]
