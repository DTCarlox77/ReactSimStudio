from __future__ import annotations

"""
Construye la composición visual de la ventana principal de ReactSim.

Este módulo separa la creación de widgets del resto de la lógica de interfaz.
Su responsabilidad es definir la estructura de paneles, pestañas, tarjetas,
tablas y áreas de resultados sobre las que luego operan los mixins de estado y
simulación.
"""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QAbstractSpinBox,
    QCheckBox,
    QComboBox,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QSplitter,
    QStackedWidget,
    QTabWidget,
    QTableWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from batch.simulation.units import SI_RATE_UNIT
from batch.ui.window.components import MetricCard, PlotCard, SectionCard


class MainWindowLayoutMixin:
    def _build_ui(self) -> None:
        """Arma la estructura global de la ventana principal."""
        central = QWidget()
        root = QVBoxLayout(central)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(8)

        root.addWidget(self._build_header_bar())

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)
        splitter.setHandleWidth(3)
        splitter.addWidget(self._build_inputs_panel())
        splitter.addWidget(self._build_results_panel())
        splitter.setSizes([470, 1030])
        root.addWidget(splitter, 1)
        root.addWidget(self._build_credits_bar())

        self.setCentralWidget(central)

    def _build_header_bar(self) -> QFrame:
        """Construye la franja superior con identidad del programa y acciones rápidas."""
        header = QFrame()
        header.setObjectName("topBar")
        layout = QHBoxLayout(header)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(14)

        copy_column = QVBoxLayout()
        copy_column.setSpacing(2)
        title = QLabel("ReactSim")
        title.setObjectName("appTitle")
        subtitle = QLabel(
            "Simulador técnico para el diseño y análisis del comportamiento de reactores batch ideales homogéneos."
        )
        subtitle.setObjectName("appSubtitle")
        subtitle.setWordWrap(True)
        copy_column.addWidget(title)
        copy_column.addWidget(subtitle)

        actions_column = QHBoxLayout()
        actions_column.setSpacing(10)
        actions_column.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.hero_status = QLabel("Preparando caso inicial")
        self.hero_status.setObjectName("statusPill")
        self.simulate_button = QPushButton("Simular caso")
        self.simulate_button.setObjectName("primaryButton")
        self.simulate_button.clicked.connect(self._run_simulation)
        self.reset_button = QPushButton("Nuevo caso limpio")
        self.reset_button.clicked.connect(self._reset_case)
        actions_column.addWidget(self.hero_status)
        actions_column.addWidget(self.reset_button)
        actions_column.addWidget(self.simulate_button)

        layout.addLayout(copy_column, 1)
        layout.addLayout(actions_column)
        return header

    def _build_inputs_panel(self) -> QWidget:
        """Construye el panel izquierdo que reúne todas las entradas del caso."""
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        header = QLabel("Parámetros")
        header.setObjectName("sectionTitle")
        layout.addWidget(header)

        self.inputs_tabs = QTabWidget()
        self.inputs_tabs.addTab(self._build_case_card(), "Datos Generales")
        self.inputs_tabs.addTab(self._build_species_card(), "Especies")
        self.inputs_tabs.addTab(self._build_kinetics_card(), "Cinética")
        self.inputs_tabs.addTab(self._build_thermal_card(), "Energía")
        self.inputs_tabs.addTab(self._build_scope_card(), "Alcance")
        layout.addWidget(self.inputs_tabs, 1)
        return panel

    def _build_results_panel(self) -> QWidget:
        """Construye el panel derecho donde se presentan los resultados."""
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        header = SectionCard(
            "Resultados",
            "Resumen numérico, gráficas, tabla y mensajes del solver en un formato de trabajo técnico.",
        )
        self.results_status = QLabel("Ejecuta una simulación para ver los resultados.")
        self.results_status.setObjectName("statusPill")
        self.results_alert = QLabel("")
        self.results_alert.setObjectName("alertBanner")
        self.results_alert.setWordWrap(True)
        self.results_alert.setVisible(False)
        header.body.addWidget(self.results_status)
        header.body.addWidget(self.results_alert)
        layout.addWidget(header)

        self.metrics_panel = QWidget()
        metrics = QGridLayout(self.metrics_panel)
        metrics.setContentsMargins(0, 0, 0, 0)
        metrics.setHorizontalSpacing(10)
        metrics.setVerticalSpacing(10)

        self.metric_conversion = MetricCard("Conversión final")
        self.metric_solver = MetricCard("Método numérico usado")
        self.metric_reference = MetricCard("Especie de referencia")
        self.metric_temperature = MetricCard("Rango térmico (T0 - Tf)")

        metrics.addWidget(self.metric_conversion, 0, 0)
        metrics.addWidget(self.metric_solver, 0, 1)
        metrics.addWidget(self.metric_reference, 1, 0)
        metrics.addWidget(self.metric_temperature, 1, 1)
        layout.addWidget(self.metrics_panel)

        # Las pestañas permiten alternar entre lectura resumida, inspección
        # gráfica, tabla numérica, mensajes y trazabilidad del cálculo.
        self.results_tabs = QTabWidget()

        summary_page = QWidget()
        summary_layout = QVBoxLayout(summary_page)
        summary_layout.setContentsMargins(8, 8, 8, 8)
        summary_layout.setSpacing(8)
        self.summary_text = QPlainTextEdit()
        self.summary_text.setReadOnly(True)
        summary_layout.addWidget(self.summary_text)

        plots_page = QWidget()
        plots_layout = QVBoxLayout(plots_page)
        plots_layout.setContentsMargins(8, 8, 8, 8)
        plots_layout.setSpacing(8)
        plots_hint = QLabel(
            "Haz clic sobre cualquier gráfica para abrir una vista ampliada con zoom y lectura de puntos."
        )
        plots_hint.setObjectName("sectionSubtitle")
        plots_hint.setWordWrap(True)
        self.plot_tabs = QTabWidget()
        self.concentration_plot = PlotCard("Perfiles de concentración", self._open_plot_viewer)
        self.conversion_plot = PlotCard("Conversión del reactivo", self._open_plot_viewer)
        self.rate_plot = PlotCard("Velocidad de reacción", self._open_plot_viewer)
        self.temperature_plot = PlotCard("Perfil térmico", self._open_plot_viewer)
        plots_layout.addWidget(plots_hint)
        self.plot_tabs.addTab(self.concentration_plot, "Concentraciones")
        self.plot_tabs.addTab(self.conversion_plot, "Conversión")
        self.plot_tabs.addTab(self.rate_plot, "Velocidad")
        self.plot_tabs.addTab(self.temperature_plot, "Temperatura")
        plots_layout.addWidget(self.plot_tabs, 1)

        table_page = QWidget()
        table_layout = QVBoxLayout(table_page)
        table_layout.setContentsMargins(8, 8, 8, 8)
        self.profile_table = QTableWidget(0, 0)
        self.profile_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.profile_table.verticalHeader().setVisible(False)
        self.profile_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        table_layout.addWidget(self.profile_table)

        messages_page = QWidget()
        messages_layout = QVBoxLayout(messages_page)
        messages_layout.setContentsMargins(8, 8, 8, 8)
        self.messages_text = QPlainTextEdit()
        self.messages_text.setReadOnly(True)
        messages_layout.addWidget(self.messages_text)

        console_page = QWidget()
        console_layout = QVBoxLayout(console_page)
        console_layout.setContentsMargins(8, 8, 8, 8)
        console_layout.setSpacing(8)
        console_hint = QLabel(
            "Muestra la secuencia del cálculo, la normalización a SI, el modelo aplicado y el diagnóstico numérico."
        )
        console_hint.setObjectName("sectionSubtitle")
        console_hint.setWordWrap(True)
        self.console_text = QTextEdit()
        self.console_text.setObjectName("consoleOutput")
        self.console_text.setReadOnly(True)
        console_layout.addWidget(console_hint)
        console_layout.addWidget(self.console_text, 1)

        self.results_tabs.addTab(summary_page, "Resumen")
        self.results_tabs.addTab(plots_page, "Gráficas")
        self.results_tabs.addTab(table_page, "Tabla")
        self.results_tabs.addTab(messages_page, "Mensajes")
        self.results_tabs.addTab(console_page, "Terminal")
        self.summary_tab_index = 0
        self.plots_tab_index = 1
        self.table_tab_index = 2
        self.messages_tab_index = 3
        self.console_tab_index = 4
        self.results_tabs.currentChanged.connect(self._sync_results_mode_layout)
        layout.addWidget(self.results_tabs, 1)

        self._set_placeholder_results()
        self._sync_results_mode_layout(self.results_tabs.currentIndex())
        return panel

    def _build_credits_bar(self) -> QFrame:
        """Construye la franja inferior con créditos institucionales del proyecto."""
        footer = QFrame()
        footer.setObjectName("creditsBar")
        layout = QHBoxLayout(footer)
        layout.setContentsMargins(8, 8, 6, 8)
        layout.setSpacing(10)

        credits_tag = QLabel("Créditos")
        credits_tag.setObjectName("creditsTag")

        credits_text = QLabel(
            "Hecho por: Carlos Adrián Espinosa Luna y Blanca Gisell Rivas Medal. "
            "Trabajo Monográfico para Optar al Título de Ingeniero Químico. "
            "Supervisado por: MSc. Juan Manuel Alonso Santos. "
            "Universidad Nacional de Ingeniería, Dirección de Área de Conocimiento de Agricultura. "
            "Versión 1.0 de ReactSim Studio."
        )
        credits_text.setObjectName("creditsText")
        credits_text.setWordWrap(True)

        layout.addWidget(credits_tag, 0, Qt.AlignmentFlag.AlignTop)
        layout.addWidget(credits_text, 1)
        return footer

    def _build_case_card(self) -> SectionCard:
        """Construye la pestaña de datos generales del caso y del solver."""
        card = SectionCard(
            "Caso y solución numérica",
            "Configura el escenario batch, la estrategia del solver y el horizonte temporal del problema.",
        )

        form = QGridLayout()
        form.setHorizontalSpacing(10)
        form.setVerticalSpacing(6)
        form.setColumnStretch(1, 1)
        form.setColumnStretch(3, 1)

        self.case_title_edit = QLineEdit("Caso batch ideal")
        self.thermal_mode_combo = QComboBox()
        self.thermal_mode_combo.addItem("Isotérmico", "isothermal")
        self.thermal_mode_combo.addItem("No isotérmico adiabático", "adiabatic")
        self.thermal_mode_combo.addItem("No isotérmico con chaqueta", "jacket")
        self.thermal_mode_combo.currentIndexChanged.connect(self._sync_thermal_visibility)

        self.solver_strategy_combo = QComboBox()
        self.solver_strategy_combo.addItem("Automático", "auto")
        self.solver_strategy_combo.addItem("Manual", "manual")
        self.solver_strategy_combo.currentIndexChanged.connect(self._sync_solver_visibility)

        self.solver_method_combo = QComboBox()
        for method in ["RK45", "Radau", "BDF"]:
            self.solver_method_combo.addItem(method, method)

        self.reference_combo = QComboBox()
        self.reference_combo.addItem("Auto (reactivo limitante)", None)

        self.volume_edit = QLineEdit("1.0")
        self.volume_unit_combo = QComboBox()
        self.volume_unit_combo.addItems(["L", "m^3"])

        self.temperature_edit = QLineEdit("298.15")
        self.temperature_unit_combo = QComboBox()
        self.temperature_unit_combo.addItems(["K", "C"])

        self.t0_edit = QLineEdit("0")
        self.t0_unit_combo = QComboBox()
        self.t0_unit_combo.addItems(["s", "min", "h"])

        self.tf_edit = QLineEdit("20")
        self.tf_unit_combo = QComboBox()
        self.tf_unit_combo.addItems(["s", "min", "h"])

        self.output_points_spin = QSpinBox()
        self.output_points_spin.setRange(20, 5000)
        self.output_points_spin.setValue(250)
        self.output_points_spin.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.UpDownArrows)

        self.table_output_rows_spin = QSpinBox()
        self.table_output_rows_spin.setRange(2, 5000)
        self.table_output_rows_spin.setValue(20)
        self.table_output_rows_spin.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.UpDownArrows)

        self.rtol_edit = QLineEdit("1e-6")
        self.atol_edit = QLineEdit("1e-9")

        form.addWidget(self._make_field_label("case_title", "Título del caso"), 0, 0)
        form.addWidget(self.case_title_edit, 0, 1, 1, 3)

        form.addWidget(self._make_field_label("thermal_mode", "Modo térmico"), 1, 0)
        form.addWidget(self.thermal_mode_combo, 1, 1)
        form.addWidget(self._make_field_label("solver_strategy", "Estrategia del solver"), 1, 2)
        form.addWidget(self.solver_strategy_combo, 1, 3)

        form.addWidget(self._make_field_label("solver_method", "Método manual"), 2, 0)
        form.addWidget(self.solver_method_combo, 2, 1)
        form.addWidget(self._make_field_label("reference_species", "Especie de referencia"), 2, 2)
        form.addWidget(self.reference_combo, 2, 3)

        form.addWidget(self._make_field_label("volume", "Volumen"), 3, 0)
        form.addWidget(self._wrap_with_unit(self.volume_edit, self.volume_unit_combo), 3, 1)
        form.addWidget(self._make_field_label("temperature", "Temperatura inicial"), 3, 2)
        form.addWidget(self._wrap_with_unit(self.temperature_edit, self.temperature_unit_combo), 3, 3)

        form.addWidget(self._make_field_label("t_start", "Tiempo inicial"), 4, 0)
        form.addWidget(self._wrap_with_unit(self.t0_edit, self.t0_unit_combo), 4, 1)
        form.addWidget(self._make_field_label("t_end", "Tiempo final"), 4, 2)
        form.addWidget(self._wrap_with_unit(self.tf_edit, self.tf_unit_combo), 4, 3)

        form.addWidget(self._make_field_label("output_points", "Puntos de salida"), 5, 0)
        form.addWidget(self.output_points_spin, 5, 1)
        form.addWidget(self._make_field_label("rtol", "rtol"), 5, 2)
        form.addWidget(self.rtol_edit, 5, 3)

        form.addWidget(self._make_field_label("atol", "atol"), 6, 0)
        form.addWidget(self.atol_edit, 6, 1)
        form.addWidget(self._make_field_label("table_output_rows", "Filas en tabla"), 6, 2)
        form.addWidget(self.table_output_rows_spin, 6, 3)

        card.body.addLayout(form)
        self._register_field_widgets("case_title", self.case_title_edit)
        self._register_field_widgets("thermal_mode", self.thermal_mode_combo)
        self._register_field_widgets("solver_strategy", self.solver_strategy_combo)
        self._register_field_widgets("solver_method", self.solver_method_combo)
        self._register_field_widgets("reference_species", self.reference_combo)
        self._register_field_widgets("volume", self.volume_edit, self.volume_unit_combo)
        self._register_field_widgets("temperature", self.temperature_edit, self.temperature_unit_combo)
        self._register_field_widgets("t_start", self.t0_edit, self.t0_unit_combo)
        self._register_field_widgets("t_end", self.tf_edit, self.tf_unit_combo)
        self._register_field_widgets("output_points", self.output_points_spin)
        self._register_field_widgets("table_output_rows", self.table_output_rows_spin)
        self._register_field_widgets("rtol", self.rtol_edit)
        self._register_field_widgets("atol", self.atol_edit)
        self.rtol_edit.textChanged.connect(lambda _text: self._update_tolerance_guidance())
        self.atol_edit.textChanged.connect(lambda _text: self._update_tolerance_guidance())
        self.output_points_spin.valueChanged.connect(
            lambda _value: self._update_table_row_guidance()
        )
        self.table_output_rows_spin.valueChanged.connect(
            lambda _value: self._update_table_row_guidance()
        )
        self._update_tolerance_guidance()
        self._update_table_row_guidance()
        self._sync_solver_visibility()
        return card

    def _build_species_card(self) -> SectionCard:
        """Construye la pestaña de especies y estequiometría."""
        card = SectionCard(
            "Especies y estequiometría",
            "Se trabaja con una sola reacción irreversible, mezcla perfecta y formulación en concentraciones.",
        )

        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)
        toolbar.addWidget(QLabel("Unidad de concentración"))
        self.concentration_unit_combo = QComboBox()
        self.concentration_unit_combo.addItems(["mol/L", "mol/m^3"])
        toolbar.addWidget(self.concentration_unit_combo)
        toolbar.addStretch(1)

        add_button = QPushButton("Agregar especie")
        add_button.clicked.connect(self._add_species_row)
        remove_button = QPushButton("Eliminar selección")
        remove_button.clicked.connect(self._remove_selected_species_rows)
        toolbar.addWidget(add_button)
        toolbar.addWidget(remove_button)
        card.body.addLayout(toolbar)

        self.species_table = QTableWidget(0, 3)
        self.species_table.setHorizontalHeaderLabels(["Especie", "nu_i", "C0"])
        self.species_table.verticalHeader().setVisible(False)
        self.species_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.species_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.species_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.species_table.cellChanged.connect(self._sync_species_dependent_widgets)
        species_table_label = self._make_field_label("species_table", "Tabla de especies")
        species_table_label.setObjectName("metricTitle")
        card.body.addWidget(species_table_label)
        card.body.addWidget(self.species_table)
        self._register_field_widgets("species_table", self.species_table)

        return card

    def _build_kinetics_card(self) -> SectionCard:
        """Construye la pestaña de configuración cinética."""
        card = SectionCard(
            "Modelo cinético",
            "La ley de potencia guiada facilita validación y unidades; el modo personalizado acepta una expresión segura en SI interno.",
        )

        header = QGridLayout()
        header.setHorizontalSpacing(10)
        header.setVerticalSpacing(8)

        self.kinetics_mode_combo = QComboBox()
        self.kinetics_mode_combo.addItem("Ley de potencia guiada", "power_law")
        self.kinetics_mode_combo.addItem("Expresión personalizada", "custom")
        self.kinetics_mode_combo.currentIndexChanged.connect(self._sync_kinetics_mode_visibility)

        self.arrhenius_check = QCheckBox("Activar Arrhenius en ley de potencia")
        self.arrhenius_check.toggled.connect(self._sync_arrhenius_visibility)

        header.addWidget(self._make_field_label("kinetics_mode", "Modo cinético"), 0, 0)
        header.addWidget(self.kinetics_mode_combo, 0, 1)
        header.addWidget(self.arrhenius_check, 0, 2, 1, 2)
        card.body.addLayout(header)

        self.kinetics_stack = QStackedWidget()
        self.kinetics_stack.addWidget(self._build_power_law_page())
        self.kinetics_stack.addWidget(self._build_custom_kinetics_page())
        card.body.addWidget(self.kinetics_stack)
        self._sync_kinetics_mode_visibility()
        self._sync_arrhenius_visibility()
        return card

    def _build_power_law_page(self) -> QWidget:
        """Construye la subvista guiada para ley de potencia."""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        self.k_frame = QFrame()
        k_layout = QFormLayout(self.k_frame)
        k_layout.setContentsMargins(0, 0, 0, 0)
        self.k_value_edit = QLineEdit("0.15")
        self.k_unit_combo = QComboBox()
        self.k_unit_combo.addItems(
            [
                SI_RATE_UNIT,
                "mol/m^3/s",
                "mol/L/s",
                "mol/m^3/min",
                "mol/L/min",
                "1/s",
                "1/min",
                "1/h",
                "m^3/mol/s",
                "L/mol/s",
                "m^3/mol/min",
                "L/mol/min",
                "m^6/mol^2/s",
                "L^2/mol^2/s",
                "m^6/mol^2/min",
                "L^2/mol^2/min",
            ]
        )
        k_layout.addRow(
            self._make_field_label("k", "k"),
            self._wrap_with_unit(self.k_value_edit, self.k_unit_combo),
        )

        self.arrhenius_frame = QFrame()
        arrhenius_layout = QFormLayout(self.arrhenius_frame)
        arrhenius_layout.setContentsMargins(0, 0, 0, 0)
        self.k0_value_edit = QLineEdit("2.5e6")
        self.k0_unit_combo = QComboBox()
        self.k0_unit_combo.addItems(self._combo_items(self.k_unit_combo))
        self.ea_value_edit = QLineEdit("55000")
        self.ea_unit_combo = QComboBox()
        self.ea_unit_combo.addItems(["J/mol", "kJ/mol"])
        arrhenius_layout.addRow(
            self._make_field_label("k0", "k0"),
            self._wrap_with_unit(self.k0_value_edit, self.k0_unit_combo),
        )
        arrhenius_layout.addRow(
            self._make_field_label("ea", "Ea"),
            self._wrap_with_unit(self.ea_value_edit, self.ea_unit_combo),
        )

        order_label = self._make_field_label("orders_table", "Órdenes por especie")
        order_label.setObjectName("metricTitle")

        self.order_table = QTableWidget(0, 2)
        self.order_table.setHorizontalHeaderLabels(["Especie", "alpha_i"])
        self.order_table.verticalHeader().setVisible(False)
        self.order_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)

        layout.addWidget(self.k_frame)
        layout.addWidget(self.arrhenius_frame)
        layout.addWidget(order_label)
        layout.addWidget(self.order_table)
        self._register_field_widgets("k", self.k_value_edit, self.k_unit_combo)
        self._register_field_widgets("k0", self.k0_value_edit, self.k0_unit_combo)
        self._register_field_widgets("ea", self.ea_value_edit, self.ea_unit_combo)
        self._register_field_widgets("orders_table", self.order_table)
        return widget

    def _build_custom_kinetics_page(self) -> QWidget:
        """Construye la subvista para cinética personalizada segura."""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        info = QLabel(
            "Escribe la velocidad escalar r(t) en SI interno. Variables disponibles: especies definidas, T, t, R y funciones exp, log, sqrt, min, max y abs."
        )
        info.setObjectName("sectionSubtitle")
        info.setWordWrap(True)

        expression_label = self._make_field_label("custom_expression", "Expresión cinética")
        expression_label.setObjectName("metricTitle")
        self.custom_expression_edit = QPlainTextEdit()
        self.custom_expression_edit.setPlaceholderText(
            "Ejemplo: 0.15 * A\nEjemplo no isotérmico: 2.5e6 * exp(-55000 / (R * T)) * A"
        )
        self.custom_expression_edit.setMinimumHeight(120)

        layout.addWidget(info)
        layout.addWidget(expression_label)
        layout.addWidget(self.custom_expression_edit)
        self._register_field_widgets("custom_expression", self.custom_expression_edit)
        return widget

    def _build_thermal_card(self) -> SectionCard:
        """Construye la pestaña de balance de energía."""
        card = SectionCard(
            "Balance de energía",
            "El modo isotérmico usa el marco general reducido. Los parámetros térmicos quedan listos para escenarios adiabáticos o con chaqueta.",
        )

        self.thermal_details = QWidget()
        form = QGridLayout(self.thermal_details)
        form.setContentsMargins(0, 0, 0, 0)
        form.setHorizontalSpacing(10)
        form.setVerticalSpacing(8)
        form.setColumnStretch(1, 1)
        form.setColumnStretch(3, 1)

        self.delta_h_edit = QLineEdit("-65000")
        self.delta_h_unit_combo = QComboBox()
        self.delta_h_unit_combo.addItems(["J/mol", "kJ/mol"])

        self.rho_edit = QLineEdit("1000")
        self.rho_unit_combo = QComboBox()
        self.rho_unit_combo.addItems(["kg/m^3"])

        self.cp_edit = QLineEdit("4180")
        self.cp_unit_combo = QComboBox()
        self.cp_unit_combo.addItems(["J/kg/K"])

        self.u_edit = QLineEdit("250")
        self.u_unit_combo = QComboBox()
        self.u_unit_combo.addItems(["W/m^2/K"])

        self.area_edit = QLineEdit("1.8")
        self.area_unit_combo = QComboBox()
        self.area_unit_combo.addItems(["m^2"])

        self.tc_edit = QLineEdit("290")
        self.tc_unit_combo = QComboBox()
        self.tc_unit_combo.addItems(["K", "C"])

        self.tmp_edit = QLineEdit("")
        self.tmp_unit_combo = QComboBox()
        self.tmp_unit_combo.addItems(["K", "C"])

        form.addWidget(self._make_field_label("delta_h", "Delta Hr"), 0, 0)
        form.addWidget(self._wrap_with_unit(self.delta_h_edit, self.delta_h_unit_combo), 0, 1)
        form.addWidget(self._make_field_label("density", "Densidad"), 0, 2)
        form.addWidget(self._wrap_with_unit(self.rho_edit, self.rho_unit_combo), 0, 3)

        form.addWidget(self._make_field_label("heat_capacity", "Cp"), 1, 0)
        form.addWidget(self._wrap_with_unit(self.cp_edit, self.cp_unit_combo), 1, 1)
        form.addWidget(self._make_field_label("u", "U"), 1, 2)
        form.addWidget(self._wrap_with_unit(self.u_edit, self.u_unit_combo), 1, 3)

        form.addWidget(self._make_field_label("area", "área A"), 2, 0)
        form.addWidget(self._wrap_with_unit(self.area_edit, self.area_unit_combo), 2, 1)
        form.addWidget(self._make_field_label("jacket_temperature", "Temperatura de chaqueta"), 2, 2)
        form.addWidget(self._wrap_with_unit(self.tc_edit, self.tc_unit_combo), 2, 3)

        form.addWidget(
            self._make_field_label("max_permissible_temperature", "Temperatura max. permisible"),
            3,
            0,
        )
        form.addWidget(
            self._wrap_with_unit(self.tmp_edit, self.tmp_unit_combo),
            3,
            1,
        )

        card.body.addWidget(self.thermal_details)
        self._register_field_widgets("delta_h", self.delta_h_edit, self.delta_h_unit_combo)
        self._register_field_widgets("density", self.rho_edit, self.rho_unit_combo)
        self._register_field_widgets("heat_capacity", self.cp_edit, self.cp_unit_combo)
        self._register_field_widgets(
            "max_permissible_temperature",
            self.tmp_edit,
            self.tmp_unit_combo,
        )
        self._register_field_widgets("u", self.u_edit, self.u_unit_combo)
        self._register_field_widgets("area", self.area_edit, self.area_unit_combo)
        self._register_field_widgets("jacket_temperature", self.tc_edit, self.tc_unit_combo)
        return card

    def _build_scope_card(self) -> SectionCard:
        """Construye la pestaña informativa sobre alcance y validación."""
        card = SectionCard(
            "Alcance y validación de ReactSim v1.0",
            "Este programa trabaja con fluidos líquidos, volumen constante, una reacción irreversible y estados formulados por concentración. La estructura ya queda preparada para crecer sin reescribir el núcleo.",
        )
        note = QLabel(
            "Referencia metodológica principal: Elementos de la Ingeniería de las Reacciones Químicas (Fogler). "
            "La validación fuerte de hoy se enfoca en el caso isotérmico real."
        )
        note.setObjectName("sectionSubtitle")
        note.setWordWrap(True)
        card.body.addWidget(note)
        return card
