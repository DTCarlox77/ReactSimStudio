from __future__ import annotations

"""
Gestiona el estado mutable de la ventana principal.

Este módulo concentra operaciones que modifican el contenido actual de la GUI:
reinicio del formulario, carga y guardado de casos, sincronización entre tablas
y controles derivados, y aplicación de datos cargados desde archivos o benchmarks.
"""

from pathlib import Path

from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QMessageBox,
    QTableWidget,
    QTableWidgetItem,
)

from batch.resources import BENCHMARKS_DIR
from batch.simulation import ValidationError, normalize_case
from batch.simulation.case_files import (
    CASE_FILE_EXTENSION,
    CaseFileError,
    load_case_file,
    save_case_file,
)


class MainWindowStateMixin:
    def _reset_case(self) -> None:
        """Restablece la GUI a un caso base coherente y listo para editar."""
        blockers = [
            QSignalBlocker(self.species_table),
            QSignalBlocker(self.order_table),
            QSignalBlocker(self.reference_combo),
        ]
        self.case_title_edit.setText("Caso batch ideal")
        self.thermal_mode_combo.setCurrentIndex(0)
        self.solver_strategy_combo.setCurrentIndex(0)
        self.solver_method_combo.setCurrentText("RK45")
        self.volume_edit.setText("1.0")
        self.volume_unit_combo.setCurrentText("L")
        self.temperature_edit.setText("298.15")
        self.temperature_unit_combo.setCurrentText("K")
        self.t0_edit.setText("0")
        self.t0_unit_combo.setCurrentText("s")
        self.tf_edit.setText("20")
        self.tf_unit_combo.setCurrentText("min")
        self.output_points_spin.setValue(250)
        self.table_output_rows_spin.setValue(20)
        self.rtol_edit.setText("1e-6")
        self.atol_edit.setText("1e-9")
        self.concentration_unit_combo.setCurrentText("mol/L")

        self.species_table.setRowCount(0)
        self._append_species_row("A", "-1", "2.0")
        self._append_species_row("P", "1", "0.0")

        self.kinetics_mode_combo.setCurrentIndex(0)
        self.arrhenius_check.setChecked(False)
        self.k_value_edit.setText("0.10")
        self.k_unit_combo.setCurrentText("1/min")
        self.k0_value_edit.setText("2.5e6")
        self.k0_unit_combo.setCurrentText("1/s")
        self.ea_value_edit.setText("55000")
        self.ea_unit_combo.setCurrentText("J/mol")
        self.custom_expression_edit.setPlainText("")

        self.delta_h_edit.setText("-65000")
        self.delta_h_unit_combo.setCurrentText("J/mol")
        self.rho_edit.setText("1000")
        self.cp_edit.setText("4180")
        self.u_edit.setText("250")
        self.area_edit.setText("1.8")
        self.tc_edit.setText("290")
        self.tc_unit_combo.setCurrentText("K")
        self.tmp_edit.setText("")
        self.tmp_unit_combo.setCurrentText("K")

        # Los bloqueadores se liberan explícitamente antes de volver a
        # sincronizar widgets dependientes.
        del blockers
        self._sync_species_dependent_widgets()
        self._sync_solver_visibility()
        self._sync_thermal_visibility()
        self._sync_kinetics_mode_visibility()
        self._sync_arrhenius_visibility()
        self._clear_validation_state()
        self._set_placeholder_results()
        self._last_simulation_input = None
        self._last_case = None
        self._last_result = None
        self._last_trace_text = ""
        self._set_calculation_console(
            "La consola mostrará aquí la normalización, el modelo aplicado y los diagnósticos del solver.",
            level="info",
        )
        self.statusBar().showMessage("Caso reiniciado.")
        self.hero_status.setText("Caso reiniciado")

    def _load_isothermal_benchmark(self) -> None:
        """Carga el benchmark isotérmico por defecto usado al iniciar la aplicación."""
        self._load_benchmark_case("fogler_batch_first_order.reactsim")

    def _open_case_file_dialog(self) -> None:
        """Abre un selector de archivo para cargar un caso `.reactsim`."""
        default_path = Path.cwd() / f"caso_batch{CASE_FILE_EXTENSION}"
        selected_path, _ = QFileDialog.getOpenFileName(
            self,
            "Abrir caso ReactSim",
            str(default_path),
            f"Casos ReactSim (*{CASE_FILE_EXTENSION})",
        )
        if not selected_path:
            return
        self._load_case_from_path(Path(selected_path), auto_run=True)

    def _save_case_file_dialog(self) -> None:
        """Guarda el estado actual de entradas como archivo `.reactsim`."""
        default_path = Path.cwd() / f"{self._safe_report_name(self.case_title_edit.text())}{CASE_FILE_EXTENSION}"
        selected_path, _ = QFileDialog.getSaveFileName(
            self,
            "Guardar caso ReactSim",
            str(default_path),
            f"Casos ReactSim (*{CASE_FILE_EXTENSION})",
        )
        if not selected_path:
            return

        destination = Path(selected_path)
        if destination.suffix.lower() != CASE_FILE_EXTENSION:
            destination = destination.with_suffix(CASE_FILE_EXTENSION)

        self._clear_validation_state()
        try:
            simulation_input = self._build_simulation_input()
            # Antes de guardar, el caso se valida para evitar persistir entradas
            # incompletas o físicamente incoherentes.
            normalize_case(simulation_input)
            save_case_file(
                simulation_input,
                destination,
                metadata={"kind": "user_case"},
            )
        except ValidationError as exc:
            self._set_calculation_console(
                "No se pudo guardar el caso porque las entradas no son coherentes todavía.\n\n"
                + "\n".join(f"- {issue}" for issue in exc.issues),
                level="error",
            )
            self._show_validation_messages(
                exc.issues,
                title="No se pudo guardar el caso",
                show_alert=True,
            )
            return
        except Exception as exc:  # pragma: no cover
            QApplication.beep()
            QMessageBox.critical(self, "Error al guardar", str(exc))
            return

        self.statusBar().showMessage(f"Caso guardado en {destination}.")
        self.hero_status.setText("Caso guardado")
        QMessageBox.information(
            self,
            "Caso guardado",
            f"El caso se guardo correctamente en:\n{destination}",
        )

    def _load_benchmark_case(self, filename: str) -> None:
        """Carga uno de los benchmarks distribuidos con el programa."""
        benchmark_path = BENCHMARKS_DIR / filename
        self._load_case_from_path(benchmark_path, auto_run=True, is_benchmark=True)

    def _load_case_from_path(
        self,
        source: Path,
        auto_run: bool = True,
        is_benchmark: bool = False,
    ) -> None:
        """Lee un archivo de caso y lo vuelca a la GUI."""
        try:
            simulation_input, metadata = load_case_file(source)
        except CaseFileError as exc:
            QApplication.beep()
            QMessageBox.warning(self, "Archivo inválido", str(exc))
            return
        except Exception as exc:  # pragma: no cover
            QApplication.beep()
            QMessageBox.critical(self, "Error al abrir caso", str(exc))
            return

        benchmark_label = str(metadata.get("label", source.stem)).strip() if is_benchmark else ""
        origin_label = (
            f"{benchmark_label} cargado" if benchmark_label else "Benchmark ReactSim cargado"
        ) if is_benchmark else "Caso cargado"
        origin_message = (
            f"Benchmark cargado desde {source.name}."
            if is_benchmark
            else f"Caso cargado desde {source.name}."
        )
        self._apply_simulation_input(
            simulation_input,
            hero_label=origin_label,
            status_message=origin_message,
            auto_run=auto_run,
        )

    def _apply_simulation_input(
        self,
        simulation_input,
        hero_label: str,
        status_message: str,
        auto_run: bool = True,
    ) -> None:
        """Aplica en la interfaz un `SimulationInput` ya reconstruido."""
        self._reset_case()
        blockers = [
            QSignalBlocker(self.species_table),
            QSignalBlocker(self.order_table),
            QSignalBlocker(self.reference_combo),
        ]

        self.case_title_edit.setText(simulation_input.title or "Caso batch ideal")
        self._set_combo_data(self.thermal_mode_combo, simulation_input.thermal.mode)
        self._set_combo_data(self.solver_strategy_combo, simulation_input.solver.strategy)
        self._set_combo_data(self.solver_method_combo, simulation_input.solver.method)
        self._set_combo_text(self.volume_unit_combo, simulation_input.volume.unit)
        self.volume_edit.setText(self._format_float(simulation_input.volume.value))
        self._set_combo_text(
            self.temperature_unit_combo,
            simulation_input.thermal.initial_temperature.unit,
        )
        self.temperature_edit.setText(
            self._format_float(simulation_input.thermal.initial_temperature.value)
        )
        self._set_combo_text(self.t0_unit_combo, simulation_input.solver.t_start.unit)
        self.t0_edit.setText(self._format_float(simulation_input.solver.t_start.value))
        self._set_combo_text(self.tf_unit_combo, simulation_input.solver.t_end.unit)
        self.tf_edit.setText(self._format_float(simulation_input.solver.t_end.value))
        self.output_points_spin.setValue(simulation_input.solver.output_points)
        self.table_output_rows_spin.setValue(simulation_input.solver.table_output_rows)
        self.rtol_edit.setText(self._format_float(simulation_input.solver.rtol))
        self.atol_edit.setText(self._format_float(simulation_input.solver.atol))

        concentration_unit = (
            simulation_input.species[0].initial_concentration.unit
            if simulation_input.species
            else self.concentration_unit_combo.currentText()
        )
        self._set_combo_text(self.concentration_unit_combo, concentration_unit)
        self.species_table.setRowCount(0)
        for species in simulation_input.species:
            self._append_species_row(
                species.name,
                self._format_float(species.stoich_coeff),
                self._format_float(species.initial_concentration.value),
            )

        self._set_combo_data(self.kinetics_mode_combo, simulation_input.kinetics.mode)
        self.arrhenius_check.setChecked(simulation_input.kinetics.use_arrhenius)
        if simulation_input.kinetics.rate_constant is not None:
            self.k_value_edit.setText(
                self._format_float(simulation_input.kinetics.rate_constant.value)
            )
            self._set_combo_text(self.k_unit_combo, simulation_input.kinetics.rate_constant.unit)
        if simulation_input.kinetics.pre_exponential_factor is not None:
            self.k0_value_edit.setText(
                self._format_float(simulation_input.kinetics.pre_exponential_factor.value)
            )
            self._set_combo_text(
                self.k0_unit_combo,
                simulation_input.kinetics.pre_exponential_factor.unit,
            )
        if simulation_input.kinetics.activation_energy is not None:
            self.ea_value_edit.setText(
                self._format_float(simulation_input.kinetics.activation_energy.value)
            )
            self._set_combo_text(
                self.ea_unit_combo,
                simulation_input.kinetics.activation_energy.unit,
            )
        self.custom_expression_edit.setPlainText(simulation_input.kinetics.custom_expression)

        self._set_combo_data(self.thermal_mode_combo, simulation_input.thermal.mode)
        if simulation_input.thermal.heat_of_reaction is not None:
            self.delta_h_edit.setText(
                self._format_float(simulation_input.thermal.heat_of_reaction.value)
            )
            self._set_combo_text(
                self.delta_h_unit_combo,
                simulation_input.thermal.heat_of_reaction.unit,
            )
        if simulation_input.thermal.density is not None:
            self.rho_edit.setText(self._format_float(simulation_input.thermal.density.value))
            self._set_combo_text(self.rho_unit_combo, simulation_input.thermal.density.unit)
        if simulation_input.thermal.heat_capacity is not None:
            self.cp_edit.setText(
                self._format_float(simulation_input.thermal.heat_capacity.value)
            )
            self._set_combo_text(
                self.cp_unit_combo,
                simulation_input.thermal.heat_capacity.unit,
            )
        if simulation_input.thermal.heat_transfer_coefficient is not None:
            self.u_edit.setText(
                self._format_float(
                    simulation_input.thermal.heat_transfer_coefficient.value
                )
            )
            self._set_combo_text(
                self.u_unit_combo,
                simulation_input.thermal.heat_transfer_coefficient.unit,
            )
        if simulation_input.thermal.heat_transfer_area is not None:
            self.area_edit.setText(
                self._format_float(simulation_input.thermal.heat_transfer_area.value)
            )
            self._set_combo_text(
                self.area_unit_combo,
                simulation_input.thermal.heat_transfer_area.unit,
            )
        if simulation_input.thermal.jacket_temperature is not None:
            self.tc_edit.setText(
                self._format_float(simulation_input.thermal.jacket_temperature.value)
            )
            self._set_combo_text(
                self.tc_unit_combo,
                simulation_input.thermal.jacket_temperature.unit,
            )
        if simulation_input.thermal.max_permissible_temperature is not None:
            self.tmp_edit.setText(
                self._format_float(
                    simulation_input.thermal.max_permissible_temperature.value
                )
            )
            self._set_combo_text(
                self.tmp_unit_combo,
                simulation_input.thermal.max_permissible_temperature.unit,
            )

        # La tabla de especies se carga primero porque de ella dependen la
        # tabla de órdenes y la lista de especies de referencia.
        del blockers
        self._sync_species_dependent_widgets()

        order_blockers = [
            QSignalBlocker(self.order_table),
            QSignalBlocker(self.reference_combo),
        ]
        for row in range(self.order_table.rowCount()):
            species_name = self._table_text(self.order_table, row, 0).strip()
            if species_name in simulation_input.kinetics.orders:
                self._set_table_item(
                    self.order_table,
                    row,
                    1,
                    self._format_float(simulation_input.kinetics.orders[species_name]),
                )

        if simulation_input.reference_species is None:
            self.reference_combo.setCurrentIndex(0)
        else:
            reference_index = self.reference_combo.findData(simulation_input.reference_species)
            self.reference_combo.setCurrentIndex(reference_index if reference_index >= 0 else 0)
        del order_blockers

        self._sync_solver_visibility()
        self._sync_thermal_visibility()
        self._sync_kinetics_mode_visibility()
        self._sync_arrhenius_visibility()
        self._clear_validation_state()
        self._set_placeholder_results()
        self._last_simulation_input = None
        self._last_case = None
        self._last_result = None
        self._last_trace_text = ""
        self._set_calculation_console(
            "Caso ReactSim cargado correctamente.\n\n"
            f"- Titulo: {simulation_input.title or 'Caso batch ideal'}\n"
            f"- Modo térmico: {simulation_input.thermal.mode}\n"
            f"- Especies: {', '.join(species.name for species in simulation_input.species)}\n"
            "Pulsa Simular o usa la carga automatica para recalcular resultados.",
            level="info",
        )
        self.hero_status.setText(hero_label)
        self.statusBar().showMessage(status_message)
        if auto_run:
            self._run_simulation(show_feedback=False)

    def _set_combo_data(self, combo, value) -> None:
        """Selecciona un valor usando el `data` interno del combo."""
        index = combo.findData(value)
        if index >= 0:
            combo.setCurrentIndex(index)

    def _set_combo_text(self, combo, value: str) -> None:
        """Selecciona un valor usando el texto visible del combo."""
        index = combo.findText(value)
        if index >= 0:
            combo.setCurrentIndex(index)

    def _format_float(self, value: float) -> str:
        """Formatea valores numéricos para volver a mostrarlos en la GUI."""
        return f"{value:.10g}"

    def _add_species_row(self) -> None:
        """Agrega una fila vacía base a la tabla de especies."""
        self._append_species_row("X", "0", "0.0")
        self._sync_species_dependent_widgets()
        self._clear_field_state("species_table")

    def _append_species_row(self, name: str, stoich: str, concentration: str) -> None:
        """Inserta una fila de especie con los valores suministrados."""
        row = self.species_table.rowCount()
        self.species_table.insertRow(row)
        self._set_table_item(self.species_table, row, 0, name)
        self._set_table_item(self.species_table, row, 1, stoich)
        self._set_table_item(self.species_table, row, 2, concentration)

    def _remove_selected_species_rows(self) -> None:
        """Elimina las filas actualmente seleccionadas en la tabla de especies."""
        selected_rows = sorted({index.row() for index in self.species_table.selectedIndexes()}, reverse=True)
        if not selected_rows:
            return
        for row in selected_rows:
            self.species_table.removeRow(row)
        self._sync_species_dependent_widgets()
        self._clear_field_state("species_table")

    def _set_table_item(
        self,
        table: QTableWidget,
        row: int,
        column: int,
        text: str,
        editable: bool = True,
    ) -> None:
        """Crea y coloca un `QTableWidgetItem` con el nivel de edición indicado."""
        item = QTableWidgetItem(text)
        if not editable:
            item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
        table.setItem(row, column, item)

    def _sync_species_dependent_widgets(self) -> None:
        """Sincroniza controles que dependen de la tabla de especies.

        A partir de la tabla principal se reconstruyen:
        - la tabla de órdenes aparentes;
        - la lista de especies de referencia válidas.
        """
        species_snapshot = []
        for row in range(self.species_table.rowCount()):
            name = self._table_text(self.species_table, row, 0).strip()
            if not name:
                continue
            stoich_value = self._safe_float(self._table_text(self.species_table, row, 1), 0.0)
            species_snapshot.append((name, stoich_value))

        previous_orders = {
            self._table_text(self.order_table, row, 0).strip(): self._table_text(self.order_table, row, 1).strip()
            for row in range(self.order_table.rowCount())
            if self._table_text(self.order_table, row, 0).strip()
        }
        previous_reference = self.reference_combo.currentData()

        # Se bloquean señales para evitar que la reconstrucción de widgets
        # genere cascadas de eventos intermedios durante la sincronización.
        blockers = [
            QSignalBlocker(self.order_table),
            QSignalBlocker(self.reference_combo),
        ]
        self.order_table.setRowCount(len(species_snapshot))
        reactants = []
        for row, (name, stoich_value) in enumerate(species_snapshot):
            self._set_table_item(self.order_table, row, 0, name, editable=False)
            default_order = previous_orders.get(name)
            if default_order is None:
                default_order = "1.0" if stoich_value < 0.0 else "0.0"
            self._set_table_item(self.order_table, row, 1, default_order)
            if stoich_value < 0.0:
                reactants.append(name)

        self.reference_combo.clear()
        self.reference_combo.addItem("Auto (reactivo limitante)", None)
        for reactant in reactants:
            self.reference_combo.addItem(reactant, reactant)

        if previous_reference in reactants:
            self.reference_combo.setCurrentIndex(reactants.index(previous_reference) + 1)
        else:
            self.reference_combo.setCurrentIndex(0)
        del blockers

    def _sync_solver_visibility(self) -> None:
        """Habilita el selector de método solo cuando la estrategia es manual."""
        manual_mode = self.solver_strategy_combo.currentData() == "manual"
        self._set_field_enabled("solver_method", manual_mode)

    def _sync_thermal_visibility(self) -> None:
        """Ajusta la visibilidad lógica de los campos térmicos según el modo."""
        mode = self.thermal_mode_combo.currentData()
        is_non_isothermal = mode != "isothermal"
        is_jacket = mode == "jacket"
        self.thermal_details.setVisible(True)
        if hasattr(self, "inputs_tabs"):
            self.inputs_tabs.setTabEnabled(3, True)
        self._set_field_enabled("delta_h", is_non_isothermal)
        self._set_field_enabled("density", is_non_isothermal)
        self._set_field_enabled("heat_capacity", is_non_isothermal)
        self._set_field_enabled("max_permissible_temperature", is_non_isothermal)
        self._set_field_enabled("u", is_jacket)
        self._set_field_enabled("area", is_jacket)
        self._set_field_enabled("jacket_temperature", is_jacket)

    def _sync_kinetics_mode_visibility(self) -> None:
        """Alterna entre ley de potencia y expresión personalizada."""
        is_power_law = self.kinetics_mode_combo.currentData() == "power_law"
        self.kinetics_stack.setCurrentIndex(0 if is_power_law else 1)
        self.arrhenius_check.setEnabled(is_power_law)
        if is_power_law:
            self._clear_field_state("custom_expression")
        else:
            self._clear_field_state("k")
            self._clear_field_state("k0")
            self._clear_field_state("ea")
            self._clear_field_state("orders_table")

    def _sync_arrhenius_visibility(self) -> None:
        """Activa o desactiva los campos asociados a Arrhenius."""
        use_arrhenius = self.arrhenius_check.isChecked()
        self.k_frame.setVisible(True)
        self.arrhenius_frame.setVisible(True)
        self._set_field_enabled("k", not use_arrhenius)
        self._set_field_enabled("k0", use_arrhenius)
        self._set_field_enabled("ea", use_arrhenius)

    def _sync_results_mode_layout(self, index: int) -> None:
        """Oculta las métricas cuando la pestaña activa es la de gráficas."""
        showing_plots = index == 1
        self.metrics_panel.setVisible(not showing_plots)

    def _update_tolerance_guidance(self) -> None:
        """Actualiza las ayudas contextuales de rtol y atol según su valor actual."""
        self._set_field_help_text("rtol", self._describe_rtol_help(self.rtol_edit.text()))
        self._set_field_help_text("atol", self._describe_atol_help(self.atol_edit.text()))

    def _update_table_row_guidance(self) -> None:
        """Actualiza la ayuda contextual del muestreo visible en la tabla."""
        table_rows = self.table_output_rows_spin.value()
        output_points = self.output_points_spin.value()
        guidance = (
            "Cantidad de filas visibles en la tabla de resultados. "
            "Este valor no cambia la integración; solo selecciona cuantas filas se muestran. "
            f"Valor actual: {table_rows}. "
        )
        if table_rows > output_points:
            guidance += (
                f"Como los puntos de salida actuales son {output_points}, la tabla podra "
                f"mostrar como máximo {output_points} filas distintas."
            )
        elif table_rows == output_points:
            guidance += "La tabla intentara mostrar todos los puntos de salida calculados."
        else:
            guidance += (
                "La tabla mostrará un muestreo uniforme de la solución para mantener legibilidad."
            )
        self._set_field_help_text("table_output_rows", guidance)

    def _safe_positive_float(self, raw_value: str) -> float | None:
        """Convierte una cadena a flotante positivo o devuelve None si no aplica."""
        try:
            value = float(raw_value.strip().replace(",", "."))
        except ValueError:
            return None
        return value if value > 0.0 else None

    def _describe_rtol_help(self, raw_value: str) -> str:
        """Describe el efecto práctico del valor actual de rtol."""
        value = self._safe_positive_float(raw_value)
        prefix = (
            "Tolerancia relativa del solver. Si aumentas rtol, el integrador acepta mas "
            "error relativo y suele bajar el costo numérico. Si la reduces, exige mas "
            "precisión y normalmente aumenta nfev."
        )
        if value is None:
            return prefix + " Debe ser un valor positivo. El valor por defecto recomendado es 1e-6."
        if value >= 1.0e-3:
            effect = "Valor muy laxo: puede acelerar la simulación, pero degradar la precisión global."
        elif value >= 1.0e-5:
            effect = "Valor relativamente laxo: reduce esfuerzo numérico con menor exigencia en la trayectoria."
        elif value >= 1.0e-7:
            effect = "Rango equilibrado para muchos casos batch. 1e-6 se usa como compromiso razonable."
        elif value >= 1.0e-9:
            effect = "Valor estricto: mejora la precisión relativa, pero incrementa el costo del solver."
        else:
            effect = "Valor muy estricto: puede disparar nfev sin cambiar mucho el resultado ingenieril."
        return f"{prefix} Valor actual: {value:.3g}. {effect}"

    def _describe_atol_help(self, raw_value: str) -> str:
        """Describe el efecto práctico del valor actual de atol."""
        value = self._safe_positive_float(raw_value)
        prefix = (
            "Tolerancia absoluta del solver. Si aumentas atol, el integrador acepta mas "
            "error cuando las variables son pequenas. Si la reduces, sigue con mas detalle "
            "las colas de concentración y temperatura cerca de cero."
        )
        if value is None:
            return prefix + " Debe ser un valor positivo. El valor por defecto recomendado es 1e-9."
        if value >= 1.0e-6:
            effect = "Valor muy laxo para variables pequenas: puede ocultar detalle al final de los perfiles."
        elif value >= 1.0e-8:
            effect = "Valor moderado: baja algo el costo numérico, con menor resolucion cerca de cero."
        elif value >= 1.0e-10:
            effect = "Rango equilibrado para este simulador. 1e-9 protege bien variables pequenas sin costo excesivo."
        else:
            effect = "Valor muy estricto: aumenta el trabajo numérico en la parte final de la solución."
        return f"{prefix} Valor actual: {value:.3g}. {effect}"

    def _field_tab_index(self, field_id: str) -> int | None:
        """Mapea cada campo lógico a la pestaña donde debe enfocarse."""
        tab_map = {
            "case_title": 0,
            "thermal_mode": 0,
            "solver_strategy": 0,
            "solver_method": 0,
            "reference_species": 0,
            "volume": 0,
            "temperature": 0,
            "t_start": 0,
            "t_end": 0,
            "output_points": 0,
            "table_output_rows": 0,
            "rtol": 0,
            "atol": 0,
            "species_table": 1,
            "kinetics_mode": 2,
            "k": 2,
            "k0": 2,
            "ea": 2,
            "orders_table": 2,
            "custom_expression": 2,
            "delta_h": 3,
            "density": 3,
            "heat_capacity": 3,
            "max_permissible_temperature": 3,
            "u": 3,
            "area": 3,
            "jacket_temperature": 3,
        }
        return tab_map.get(field_id)

    def _unique_issues(self, issues: list[str]) -> list[str]:
        """Elimina duplicados preservando el orden original de los mensajes."""
        return list(dict.fromkeys(issue.strip() for issue in issues if issue.strip()))

    def _infer_issue_field_ids(self, issue: str) -> list[str]:
        """Intenta asociar un mensaje de validación con uno o más campos de la GUI."""
        text = issue.casefold()
        matches: list[str] = []
        keyword_map = {
            "reference_species": ["especie de referencia", "reactivo presente en la tabla"],
            "volume": ["volumen"],
            "temperature": ["temperatura inicial"],
            "t_start": ["tiempo inicial"],
            "t_end": ["tiempo final"],
            "output_points": ["puntos de salida"],
            "table_output_rows": ["filas visibles en la tabla", "filas en tabla"],
            "rtol": ["rtol"],
            "atol": ["atol"],
            "species_table": [
                "tabla de especies",
                "especie fila",
                "esta repetida",
                "coeficiente estequiométrico",
                "concentración inicial",
                "nu_i de la fila",
                "c0 de la especie",
                "debes definir al menos una especie",
                "reactivo con coeficiente estequiométrico negativo",
                "producto con coeficiente estequiométrico positivo",
                "reactivo debe iniciar con concentración positiva",
            ],
            "orders_table": ["orden de reacción"],
            "k": ["constante cinética k", "el valor de k no es numérico"],
            "k0": ["falta definir k0", "el valor de k0 no es numérico"],
            "ea": ["energía de activación", "el valor de ea no es numérico"],
            "custom_expression": ["expresión personalizada"],
            "delta_h": ["calor de reacción", "delta hr"],
            "density": ["densidad"],
            "heat_capacity": ["calor específico", "el valor de cp no es numérico"],
            "max_permissible_temperature": ["temperatura máxima permisible"],
            "u": ["coeficiente u", "el valor de u no es numérico"],
            "area": ["area a", "unidad de area"],
            "jacket_temperature": ["temperatura de chaqueta"],
        }

        for field_id, keywords in keyword_map.items():
            if any(keyword in text for keyword in keywords):
                matches.append(field_id)

        if "tiempo final debe ser mayor" in text:
            matches.extend(["t_start", "t_end"])
        if "tolerancias numericas" in text:
            matches.extend(["rtol", "atol"])
        if "la unidad de k no es compatible" in text or "orden total de la reacción" in text:
            matches.append("orders_table")
            matches.append("k0" if self.arrhenius_check.isChecked() else "k")
        if "modo con chaqueta requiere u y a positivos" in text:
            matches.extend(["u", "area"])
        if "la velocidad de reacción" in text or "expresión cinética" in text:
            if self.kinetics_mode_combo.currentData() == "custom":
                matches.append("custom_expression")
            else:
                matches.append("k0" if self.arrhenius_check.isChecked() else "k")
                matches.append("orders_table")

        return list(dict.fromkeys(matches))

    def _focus_first_invalid_field(self, field_ids: list[str]) -> None:
        """Mueve el foco al primer campo inválido disponible para edición."""
        for field_id in field_ids:
            tab_index = self._field_tab_index(field_id)
            if tab_index is not None and hasattr(self, "inputs_tabs"):
                self.inputs_tabs.setCurrentIndex(tab_index)
            for widget in self._field_widgets.get(field_id, []):
                if widget.isEnabled() and widget.isVisible():
                    widget.setFocus(Qt.FocusReason.OtherFocusReason)
                    return

    def _show_issue_alert(self, title: str, issues: list[str], critical: bool = False) -> None:
        """Muestra un cuadro de diálogo resumido con los problemas detectados."""
        self._play_error_sound()
        prefix = (
            "La simulación no pudo completarse. Corrige estos puntos:"
            if not critical
            else "La simulación se detuvo. Revisa estos puntos antes de reintentar:"
        )
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Critical if critical else QMessageBox.Icon.Warning)
        box.setWindowTitle(title)
        box.setText(f"{prefix}\n\n" + "\n".join(f"- {issue}" for issue in issues))
        box.exec()
