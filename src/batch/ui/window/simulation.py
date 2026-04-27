from __future__ import annotations

"""
Convierte la entrada visual del usuario en simulaciones ejecutables y resultados visibles.

Este módulo enlaza la GUI con el núcleo `batch.simulation`: arma el
`SimulationInput`, ejecuta la validación y la simulación, y luego adapta la
salida del motor numérico al formato que usan las tarjetas, gráficas, tablas,
mensajes y reportes.
"""

import re
from pathlib import Path

import numpy as np
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox, QLineEdit, QTableWidget

from batch.simulation import (
    KineticsInput,
    QuantityInput,
    SimulationInput,
    SimulationRuntimeError,
    SolverInput,
    SpeciesInput,
    ThermalInput,
    ValidationError,
    normalize_case,
    simulate_case,
)
from batch.ui.window.components import PlotMarker, PlotReferenceLine
from batch.ui.window.reporting import export_case_report
from batch.ui.window.tracing import (
    build_calculation_trace,
    build_runtime_error_trace,
    build_validation_trace,
)


class MainWindowSimulationMixin:
    def _build_simulation_input(self) -> SimulationInput:
        """Reconstruye el contrato completo de entrada a partir de la interfaz."""
        issues: list[str] = []
        species_inputs: list[SpeciesInput] = []
        concentration_unit = self.concentration_unit_combo.currentText()
        for row in range(self.species_table.rowCount()):
            name = self._table_text(self.species_table, row, 0).strip()
            stoich_text = self._table_text(self.species_table, row, 1).strip()
            concentration_text = self._table_text(self.species_table, row, 2).strip()
            if not name and not stoich_text and not concentration_text:
                continue
            if not name:
                issues.append(f"La fila {row + 1} de la tabla de especies necesita un nombre.")
                continue
            stoich = self._read_table_float(
                self.species_table,
                row,
                1,
                f"nu_i de la fila {row + 1}",
                "species_table",
                issues,
            )
            concentration = self._read_table_float(
                self.species_table,
                row,
                2,
                f"C0 de la especie {name}",
                "species_table",
                issues,
            )
            if stoich is None or concentration is None:
                continue
            species_inputs.append(
                SpeciesInput(
                    name=name,
                    stoich_coeff=stoich,
                    initial_concentration=QuantityInput(concentration, concentration_unit),
                )
            )

        # La cinética se arma en uno de dos formatos posibles: ley de potencia
        # guiada o expresión personalizada. Ambos terminan en el mismo contrato.
        kinetics_mode = self.kinetics_mode_combo.currentData()
        if kinetics_mode == "power_law":
            orders: dict[str, float] = {}
            for row in range(self.order_table.rowCount()):
                species_name = self._table_text(self.order_table, row, 0).strip()
                if not species_name:
                    continue
                order_value = self._read_table_float(
                    self.order_table,
                    row,
                    1,
                    f"orden de reacción de la fila {row + 1}",
                    "orders_table",
                    issues,
                )
                if order_value is None:
                    continue
                orders[species_name] = order_value

            k_value = None
            k0_value = None
            ea_value = None
            if self.arrhenius_check.isChecked():
                k0_value = self._read_line_float(self.k0_value_edit, "k0", "k0", issues)
                ea_value = self._read_line_float(self.ea_value_edit, "Ea", "ea", issues)
            else:
                k_value = self._read_line_float(self.k_value_edit, "k", "k", issues)

            kinetics_input = KineticsInput(
                mode="power_law",
                use_arrhenius=self.arrhenius_check.isChecked(),
                rate_constant=None
                if self.arrhenius_check.isChecked()
                else QuantityInput(
                    k_value,
                    self.k_unit_combo.currentText(),
                ),
                pre_exponential_factor=None
                if not self.arrhenius_check.isChecked()
                else QuantityInput(
                    k0_value,
                    self.k0_unit_combo.currentText(),
                ),
                activation_energy=None
                if not self.arrhenius_check.isChecked()
                else QuantityInput(
                    ea_value,
                    self.ea_unit_combo.currentText(),
                ),
                orders=orders,
                custom_expression="",
            )
        else:
            kinetics_input = KineticsInput(
                mode="custom",
                custom_expression=self.custom_expression_edit.toPlainText(),
            )

        # El bloque térmico solo exige ciertos parámetros cuando el caso deja de
        # ser isotérmico, y añade U, A y Tc si además existe chaqueta.
        thermal_mode = self.thermal_mode_combo.currentData()
        initial_temperature = self._read_line_float(
            self.temperature_edit,
            "temperatura inicial",
            "temperature",
            issues,
        )
        delta_h_value = None
        density_value = None
        heat_capacity_value = None
        u_value = None
        area_value = None
        jacket_temperature_value = None
        max_permissible_temperature_value = None
        if thermal_mode != "isothermal":
            delta_h_value = self._read_line_float(self.delta_h_edit, "Delta Hr", "delta_h", issues)
            density_value = self._read_line_float(self.rho_edit, "densidad", "density", issues)
            heat_capacity_value = self._read_line_float(
                self.cp_edit,
                "Cp",
                "heat_capacity",
                issues,
            )
            max_permissible_temperature_value = self._read_optional_line_float(
                self.tmp_edit,
                "temperatura máxima permisible",
                "max_permissible_temperature",
                issues,
            )
        if thermal_mode == "jacket":
            u_value = self._read_line_float(self.u_edit, "U", "u", issues)
            area_value = self._read_line_float(self.area_edit, "área A", "area", issues)
            jacket_temperature_value = self._read_line_float(
                self.tc_edit,
                "temperatura de chaqueta",
                "jacket_temperature",
                issues,
            )

        volume_value = self._read_line_float(self.volume_edit, "volumen", "volume", issues)
        t_start_value = self._read_line_float(self.t0_edit, "tiempo inicial", "t_start", issues)
        t_end_value = self._read_line_float(self.tf_edit, "tiempo final", "t_end", issues)
        rtol_value = self._read_line_float(self.rtol_edit, "rtol", "rtol", issues)
        atol_value = self._read_line_float(self.atol_edit, "atol", "atol", issues)

        # La construcción de entradas agrega errores locales para poder reportar
        # varias inconsistencias a la vez antes de interrumpir el flujo.
        if issues:
            raise ValidationError(self._unique_issues(issues))

        thermal_input = ThermalInput(
            mode=thermal_mode,
            initial_temperature=QuantityInput(
                initial_temperature,
                self.temperature_unit_combo.currentText(),
            ),
            max_permissible_temperature=None
            if thermal_mode == "isothermal" or max_permissible_temperature_value is None
            else QuantityInput(
                max_permissible_temperature_value,
                self.tmp_unit_combo.currentText(),
            ),
            heat_of_reaction=None
            if thermal_mode == "isothermal"
            else QuantityInput(
                delta_h_value,
                self.delta_h_unit_combo.currentText(),
            ),
            density=None
            if thermal_mode == "isothermal"
            else QuantityInput(
                density_value,
                self.rho_unit_combo.currentText(),
            ),
            heat_capacity=None
            if thermal_mode == "isothermal"
            else QuantityInput(
                heat_capacity_value,
                self.cp_unit_combo.currentText(),
            ),
            heat_transfer_coefficient=None
            if thermal_mode != "jacket"
            else QuantityInput(
                u_value,
                self.u_unit_combo.currentText(),
            ),
            heat_transfer_area=None
            if thermal_mode != "jacket"
            else QuantityInput(
                area_value,
                self.area_unit_combo.currentText(),
            ),
            jacket_temperature=None
            if thermal_mode != "jacket"
            else QuantityInput(
                jacket_temperature_value,
                self.tc_unit_combo.currentText(),
            ),
        )

        return SimulationInput(
            title=self.case_title_edit.text().strip(),
            volume=QuantityInput(
                volume_value,
                self.volume_unit_combo.currentText(),
            ),
            reference_species=self.reference_combo.currentData(),
            species=species_inputs,
            kinetics=kinetics_input,
            thermal=thermal_input,
            solver=SolverInput(
                strategy=self.solver_strategy_combo.currentData(),
                method=self.solver_method_combo.currentData(),
                t_start=QuantityInput(
                    t_start_value,
                    self.t0_unit_combo.currentText(),
                ),
                t_end=QuantityInput(
                    t_end_value,
                    self.tf_unit_combo.currentText(),
                ),
                output_points=self.output_points_spin.value(),
                table_output_rows=self.table_output_rows_spin.value(),
                rtol=rtol_value,
                atol=atol_value,
            ),
        )

    def _run_simulation(self, show_feedback: bool = True) -> None:
        """Ejecuta la validación, la simulación y la actualización completa de resultados."""
        self._clear_validation_state()
        try:
            simulation_input = self._build_simulation_input()
            case = normalize_case(simulation_input)
            result = simulate_case(case)
        except ValidationError as exc:
            self._set_calculation_console(build_validation_trace(exc.issues), level="error")
            self._show_validation_messages(
                exc.issues,
                title="Entradas invalidas",
                show_alert=show_feedback,
            )
            self.hero_status.setText("Entradas invalidas")
            self.results_status.setText("Corrige las entradas para volver a simular.")
            self.statusBar().showMessage("Hay entradas invalidas en el caso.")
            if show_feedback:
                self._flash_messages("No se pudo ejecutar la simulación por errores de validación.")
            return
        except SimulationRuntimeError as exc:
            self._set_calculation_console(build_runtime_error_trace(str(exc)), level="error")
            self._show_validation_messages(
                [str(exc)],
                title="Error durante la simulación",
                show_alert=show_feedback,
                critical=True,
            )
            self.hero_status.setText("Error del motor")
            self.results_status.setText("La integración se detuvo por un problema físico o numérico.")
            self.statusBar().showMessage("La simulación falló durante la integración.")
            if show_feedback:
                self._flash_messages("La simulación falló por un problema físico o numérico.")
            return
        except Exception as exc:  # pragma: no cover
            self._play_error_sound()
            QMessageBox.critical(self, "Error inesperado", str(exc))
            return

        # Solo si la simulación completa termina correctamente se conserva el
        # caso y el resultado como referencia para exportación y trazas.
        self._clear_validation_state()
        self._apply_result(case, result)
        self._last_simulation_input = simulation_input
        self._last_case = case
        self._last_result = result
        self._last_trace_text = build_calculation_trace(simulation_input, case, result)
        console_level = "warning" if result.warnings else "success"
        self._set_calculation_console(self._last_trace_text, level=console_level)
        self.hero_status.setText("Simulación ejecutada")
        self.results_status.setText("Solucion numerica disponible y lista para inspeccion.")
        self.statusBar().showMessage(f"Simulación completada con {result.solver_method}.")
        if show_feedback:
            self._flash_messages("Simulación completada correctamente.")
            self._show_success_alert(result)

    def _apply_result(self, case, result) -> None:
        """Traduce el `SimulationResult` al formato visible en la interfaz."""
        time_unit = self.tf_unit_combo.currentText()
        concentration_unit = self.concentration_unit_combo.currentText()
        temperature_unit = self.temperature_unit_combo.currentText()

        time_values = self._display_time_values(result.time, time_unit)
        concentration_series = {
            species_name: self._display_concentration_values(values, concentration_unit)
            for species_name, values in result.concentrations.items()
        }
        conversion = result.conversion
        rate_values = result.rate

        # El modo isotérmico no integra T como estado, pero la interfaz necesita
        # un perfil térmico explícito para mantener una presentación homogénea.
        if result.temperature is None:
            temperature_series = self._display_temperature_values(
                [case.thermal.initial_temperature for _ in result.time],
                temperature_unit,
            )
            temperature_note = "Modo isotérmico: la temperatura permanece constante."
        else:
            temperature_series = self._display_temperature_values(result.temperature, temperature_unit)
            temperature_note = "Perfil térmico acoplado al balance de energía."

        # El tiempo recomendado de parada se recalcula a unidades de
        # visualización para usarlo tanto en métricas como en gráficas.
        recommended_time_display = (
            None
            if result.recommended_stop_time is None
            else self._display_time_values([result.recommended_stop_time], time_unit)[0]
        )
        recommended_index = result.recommended_stop_index
        recommended_marker: list[PlotMarker] = []
        recommended_reference_lines: list[PlotReferenceLine] = []
        if (
            recommended_time_display is not None
            and recommended_index is not None
            and 0 <= recommended_index < len(conversion)
        ):
            recommended_reference_lines.append(
                PlotReferenceLine(
                    orientation="vertical",
                    value=recommended_time_display,
                    label="t recomendado",
                    color="#7c8cff",
                    linestyle="--",
                )
            )
            recommended_marker.append(
                PlotMarker(
                    x=recommended_time_display,
                    y=conversion[recommended_index],
                    label="Tiempo recomendado",
                    annotation=f"t rec.: {recommended_time_display:.4g} {time_unit}",
                    color="#1f4fff",
                )
            )

        tmp_display = None
        temperature_reference_lines = list(recommended_reference_lines)
        if result.max_permissible_temperature is not None:
            tmp_display = self._display_temperature_values(
                [result.max_permissible_temperature],
                temperature_unit,
            )[0]
            temperature_reference_lines.append(
                PlotReferenceLine(
                    orientation="horizontal",
                    value=tmp_display,
                    label="TMP",
                    color="#d92d20" if result.max_temperature_exceeded else "#f59e0b",
                    linestyle="--",
                )
            )

        temperature_note_parts = [temperature_note]
        if recommended_time_display is not None:
            temperature_note_parts.append(
                f"Tiempo recomendado de parada: {recommended_time_display:.4g} {time_unit}."
            )
        if tmp_display is not None:
            temperature_note_parts.append(
                f"TMP configurada: {tmp_display:.4g} {temperature_unit}."
            )
        temperature_note = " ".join(temperature_note_parts)

        if result.temperature is None:
            temperature_metric_note = f"T = {temperature_series[0]:.2f} {temperature_unit}"
        else:
            temperature_metric_note = f"Inicio: {temperature_series[0]:.2f} {temperature_unit}"
        if tmp_display is not None:
            tmp_status = "superada" if result.max_temperature_exceeded else "no superada"
            temperature_metric_note += f" | TMP: {tmp_display:.2f} {temperature_unit} ({tmp_status})"

        # Las tarjetas métricas resumen solo lo indispensable para que la
        # lectura inicial del caso no dependa de abrir pestañas adicionales.
        self.metric_conversion.set_metric(
            f"{conversion[-1] * 100:.1f}%",
            f"Reactivo de referencia: {result.reference_species}",
        )
        self.metric_solver.set_metric(
            result.solver_method,
            f"Estrategia: {result.solver_strategy} | nfev: {result.solver_diagnostics.get('nfev', '--')}",
        )
        self.metric_reference.set_metric(
            result.reference_species,
            f"Reactivo limitante automático: {result.limiting_species}",
        )
        if result.temperature is None:
            self.metric_temperature.set_metric(
                "Isotérmico",
                temperature_metric_note,
            )
        else:
            self.metric_temperature.set_metric(
                f"{max(temperature_series):.2f} {temperature_unit}",
                temperature_metric_note,
            )

        self.concentration_plot.plot_series(
            time_values,
            concentration_series,
            f"Tiempo [{time_unit}]",
            f"Concentración [{concentration_unit}]",
            note="Perfiles calculados por solve_ivp para cada especie.",
            reference_lines=recommended_reference_lines,
        )
        self.conversion_plot.plot_series(
            time_values,
            {f"X_{result.reference_species}": conversion},
            f"Tiempo [{time_unit}]",
            "Conversión [-]",
            note="Conversión basada en la especie seleccionada o en el limitante automático.",
            markers=recommended_marker,
            reference_lines=recommended_reference_lines,
        )
        self.rate_plot.plot_series(
            time_values,
            {"r": rate_values},
            f"Tiempo [{time_unit}]",
            "Velocidad [SI]",
            note="Velocidad escalar de la reacción irreversible.",
            reference_lines=recommended_reference_lines,
        )
        self.temperature_plot.plot_series(
            time_values,
            {"T": temperature_series},
            f"Tiempo [{time_unit}]",
            f"Temperatura [{temperature_unit}]",
            note=temperature_note,
            reference_lines=temperature_reference_lines,
        )

        # La banda de alerta sintetiza hallazgos operativos relevantes: tiempo
        # recomendado y cumplimiento de temperatura máxima permisible.
        alert_messages: list[str] = []
        alert_level = "info"
        if recommended_time_display is not None:
            if recommended_index is not None and recommended_index < len(time_values) - 1:
                alert_messages.append(
                    f"Tiempo recomendado de parada: {recommended_time_display:.4g} {time_unit}."
                )
            else:
                alert_messages.append(
                    f"No se detecto una meseta anticipada; el tiempo recomendado coincide con el tiempo final ({recommended_time_display:.4g} {time_unit})."
                )
        if tmp_display is not None and result.temperature is not None:
            if result.max_temperature_exceeded:
                alert_level = "warning"
                alert_messages.append(
                    "El diseño no cumple la temperatura máxima permisible configurada. "
                    f"TMP = {tmp_display:.4g} {temperature_unit} y Tmax = {max(temperature_series):.4g} {temperature_unit}."
                )
            else:
                alert_messages.append(
                    f"La TMP configurada ({tmp_display:.4g} {temperature_unit}) no fue superada."
                )
        self._set_results_alert(" ".join(alert_messages), level=alert_level)

        summary_lines = [
            f"Caso: {case.title}",
            f"Modo térmico: {case.thermal.mode}",
            f"Volumen: {case.volume:.6g} m^3",
            f"Especie de referencia: {result.reference_species}",
            f"Método resuelto: {result.solver_method}",
            f"Métodos intentados: {result.solver_diagnostics.get('attempted_methods', result.solver_method)}",
            f"Conversión final: {conversion[-1]:.6f}",
            f"Velocidad máxima: {max(rate_values):.6g} SI",
        ]
        if recommended_time_display is not None:
            summary_lines.append(
                f"Tiempo recomendado de parada: {recommended_time_display:.6g} {time_unit}"
            )
        summary_lines.extend(["", "Concentraciones finales:"])
        for species_name, values in concentration_series.items():
            summary_lines.append(f"  - {species_name}: {values[-1]:.6g} {concentration_unit}")
        if result.temperature is not None:
            summary_lines.extend(
                [
                    "",
                    f"Temperatura máxima: {max(temperature_series):.6g} {temperature_unit}",
                    f"Temperatura final: {temperature_series[-1]:.6g} {temperature_unit}",
                ]
            )
            if tmp_display is not None:
                summary_lines.append(
                    f"Temperatura máxima permisible: {tmp_display:.6g} {temperature_unit}"
                )
                summary_lines.append(
                    "Cumplimiento TMP: NO"
                    if result.max_temperature_exceeded
                    else "Cumplimiento TMP: SI"
                )
        self.summary_text.setPlainText("\n".join(summary_lines))

        message_lines = [result.message, ""]
        message_lines.append("Diagnóstico numérico:")
        message_lines.append(f"- Método final: {result.solver_method}")
        message_lines.append(
            f"- Métodos intentados: {result.solver_diagnostics.get('attempted_methods', result.solver_method)}"
        )
        message_lines.append(f"- nfev: {result.solver_diagnostics.get('nfev', '--')}")
        if result.solver_diagnostics.get("njev") is not None:
            message_lines.append(f"- njev: {result.solver_diagnostics['njev']}")
        if result.solver_diagnostics.get("nlu") is not None:
            message_lines.append(f"- nlu: {result.solver_diagnostics['nlu']}")
        if recommended_time_display is not None:
            message_lines.append(
                f"- Tiempo recomendado de parada: {recommended_time_display:.6g} {time_unit}"
            )
        if tmp_display is not None and result.temperature is not None:
            message_lines.append(f"- TMP configurada: {tmp_display:.6g} {temperature_unit}")
            message_lines.append(
                "- El diseño excede la TMP configurada."
                if result.max_temperature_exceeded
                else "- El diseño se mantiene dentro de la TMP configurada."
            )
        if result.warnings:
            message_lines.append("")
            message_lines.append("Advertencias:")
            message_lines.extend(f"- {warning}" for warning in result.warnings)
        else:
            message_lines.append("")
            message_lines.append("Sin advertencias internas.")
        self.messages_text.setPlainText("\n".join(message_lines))

        self._populate_profile_table(
            time_values,
            concentration_series,
            temperature_series,
            conversion,
            rate_values,
            time_unit,
            concentration_unit,
            temperature_unit,
            case.solver.table_output_rows,
        )

    def _populate_profile_table(
        self,
        time_values: list[float],
        concentration_series: dict[str, list[float]],
        temperature_values: list[float],
        conversion: list[float],
        rate_values: list[float],
        time_unit: str,
        concentration_unit: str,
        temperature_unit: str,
        table_row_limit: int,
    ) -> None:
        """Llena la tabla de perfiles con una muestra representativa de la solución."""
        headers = [f"t [{time_unit}]"]
        headers.extend(f"{name} [{concentration_unit}]" for name in concentration_series)
        headers.extend([f"T [{temperature_unit}]", "X [-]", "r [SI]"])

        # La tabla muestra un subconjunto uniforme de la solución para conservar
        # legibilidad incluso cuando el solver genera cientos o miles de puntos.
        indices = np.linspace(
            0,
            len(time_values) - 1,
            min(table_row_limit, len(time_values)),
            dtype=int,
        )
        unique_indices = list(dict.fromkeys(int(index) for index in indices))

        self.profile_table.setColumnCount(len(headers))
        self.profile_table.setHorizontalHeaderLabels(headers)
        self.profile_table.setRowCount(len(unique_indices))

        for row_index, data_index in enumerate(unique_indices):
            values = [f"{time_values[data_index]:.6g}"]
            for species_name in concentration_series:
                values.append(f"{concentration_series[species_name][data_index]:.6g}")
            values.extend(
                [
                    f"{temperature_values[data_index]:.6g}",
                    f"{conversion[data_index]:.6g}",
                    f"{rate_values[data_index]:.6g}",
                ]
            )

            for column_index, value in enumerate(values):
                self._set_table_item(self.profile_table, row_index, column_index, value, editable=False)

    def _show_validation_messages(
        self,
        issues: list[str],
        title: str,
        show_alert: bool = False,
        critical: bool = False,
    ) -> None:
        """Refleja en la GUI los errores detectados antes o durante la simulación."""
        issues = self._unique_issues(issues)
        self._set_placeholder_results()
        invalid_field_ids: list[str] = []
        for issue in issues:
            field_ids = self._infer_issue_field_ids(issue)
            invalid_field_ids.extend(field_ids)
            for field_id in field_ids:
                self._mark_field_invalid(field_id, issue)
        invalid_field_ids = list(dict.fromkeys(invalid_field_ids))
        self._focus_first_invalid_field(invalid_field_ids)
        self.results_tabs.setCurrentIndex(self.console_tab_index)
        self.messages_text.setPlainText("\n".join(f"- {issue}" for issue in issues))
        self.summary_text.setPlainText(
            "La simulación no pudo ejecutarse porque el contrato de entradas no es coherente todavía."
        )
        if show_alert:
            self._show_issue_alert(title, issues, critical=critical)

    def _set_placeholder_results(self) -> None:
        """Restaura el panel de resultados a un estado vacío y consistente."""
        self.metric_conversion.set_metric("--", "Esperando ejecución")
        self.metric_solver.set_metric("--", "Elige automático o manual")
        self.metric_reference.set_metric("--", "Se resolvera con el limitante por defecto")
        self.metric_temperature.set_metric("--", "El modo térmico definirá este panel")
        self._set_results_alert("", visible=False)
        self.concentration_plot.show_message("Configura especies y ejecuta una simulación.")
        self.conversion_plot.show_message("La conversión aparecerá aqué.")
        self.rate_plot.show_message("La velocidad de reacción aparecerá aqué.")
        self.temperature_plot.show_message("El perfil térmico se habilita según el modo seleccionado.")
        self.summary_text.setPlainText("Todavía no hay resultados calculados.")
        self.messages_text.setPlainText("Sin mensajes por ahora.")
        self.profile_table.setRowCount(0)
        self.profile_table.setColumnCount(0)

    def _flash_messages(self, text: str) -> None:
        """Inserta un mensaje breve al inicio del panel de mensajes."""
        current = self.messages_text.toPlainText().strip()
        if current:
            self.messages_text.setPlainText(f"{text}\n\n{current}")
        else:
            self.messages_text.setPlainText(text)

    def _show_success_alert(self, result) -> None:
        """Muestra confirmación visual y sonora de simulación completada."""
        self._play_success_sound()
        message = "La simulación se completó correctamente."
        if result.warnings:
            message += (
                "\n\nSe detectaron advertencias del modelo o del método numérico. "
                "Revisa la consola y la pestana de mensajes."
            )
        QMessageBox.information(
            self,
            "Simulación completada",
            message,
        )

    def _export_current_case(self) -> None:
        """Genera un reporte PDF a partir del último caso simulado con éxito."""
        if (
            self._last_simulation_input is None
            or self._last_case is None
            or self._last_result is None
        ):
            QApplication.beep()
            QMessageBox.information(
                self,
                "Sin simulación valida",
                "Primero ejecuta una simulación valida para exportar el caso.",
            )
            return

        base_name = self._safe_report_name(self._last_case.title)
        default_path = Path.cwd() / f"{base_name}.pdf"
        selected_path, _ = QFileDialog.getSaveFileName(
            self,
            "Exportar caso simulado",
            str(default_path),
            "PDF (*.pdf)",
        )
        if not selected_path:
            return

        destination = Path(selected_path)
        if destination.suffix.lower() != ".pdf":
            destination = destination.with_suffix(".pdf")

        # Solo se exportan las gráficas que tengan un payload válido en memoria.
        plot_payloads = [
            payload
            for payload in [
                self.concentration_plot.payload,
                self.conversion_plot.payload,
                self.rate_plot.payload,
                self.temperature_plot.payload,
            ]
            if payload is not None
        ]

        try:
            export_case_report(
                destination=destination,
                simulation_input=self._last_simulation_input,
                case=self._last_case,
                result=self._last_result,
                plot_payloads=plot_payloads,
                trace_text=self._last_trace_text,
                summary_text=self.summary_text.toPlainText(),
                messages_text=self.messages_text.toPlainText(),
            )
        except Exception as exc:  # pragma: no cover
            QApplication.beep()
            QMessageBox.critical(self, "Error al exportar", str(exc))
            return

        self.statusBar().showMessage(f"Reporte exportado en {destination}.")
        QMessageBox.information(
            self,
            "Exportación completada",
            f"Se genero el reporte del caso en:\n{destination}",
        )

    def _show_about(self) -> None:
        """Muestra el cuadro de información general del programa."""
        QMessageBox.information(
            self,
            "Acerca de ReactSim Studio v1.0",
            "ReactSim\n\n"
            "Programa de Simulación para reactores batch ideales.\n"
            "Base actual:\n"
            "- Python - PySide6\n"
            "- Motor isotérmico real con solve_ivp\n"
            "- Base preparada para casos adiabáticos y con chaqueta\n"
            "- Enfoque metodológico alineado con Fogler"
            "\n\n"
            "Desarrollado por:\n"
            "Br. Carlos Adrián Espinosa Luna\n"
            "Br. Blanca Gisell Rivas Medal"
        )

    def _read_line_float(
        self,
        line_edit: QLineEdit,
        label: str,
        field_id: str,
        issues: list[str],
    ) -> float | None:
        """Lee y valida un valor numérico obligatorio desde un `QLineEdit`."""
        return self._parse_float(line_edit.text(), label, field_id, issues)

    def _read_optional_line_float(
        self,
        line_edit: QLineEdit,
        label: str,
        field_id: str,
        issues: list[str],
    ) -> float | None:
        """Lee un valor opcional; devuelve `None` cuando el campo está vacío."""
        raw_value = line_edit.text().strip()
        if not raw_value:
            self._clear_field_state(field_id)
            return None
        return self._parse_float(raw_value, label, field_id, issues)

    def _read_table_float(
        self,
        table: QTableWidget,
        row: int,
        column: int,
        label: str,
        field_id: str,
        issues: list[str],
    ) -> float | None:
        """Lee un valor numérico desde una celda de tabla."""
        return self._parse_float(self._table_text(table, row, column), label, field_id, issues)

    def _parse_float(
        self,
        raw_value: str,
        label: str,
        field_id: str,
        issues: list[str],
    ) -> float | None:
        """Convierte una cadena a flotante y registra el error en la GUI si falla."""
        value = raw_value.strip().replace(",", ".")
        try:
            return float(value)
        except ValueError:
            issues.append(f"El valor de {label} no es numérico.")
            self._mark_field_invalid(field_id, f"El valor de {label} no es numérico.")
            return None

    def _safe_report_name(self, title: str) -> str:
        """Convierte el título del caso en un nombre seguro para archivo."""
        normalized = re.sub(r"[^A-Za-z0-9_-]+", "_", title.strip())
        normalized = normalized.strip("_")
        return normalized or "reactsim_reporte"

    def _safe_float(self, raw_value: str, default: float) -> float:
        """Convierte una cadena a flotante o devuelve un valor por defecto."""
        try:
            return float(raw_value.strip().replace(",", "."))
        except ValueError:
            return default

    def _table_text(self, table: QTableWidget, row: int, column: int) -> str:
        """Obtiene el texto de una celda, devolviendo cadena vacía si no existe."""
        item = table.item(row, column)
        return "" if item is None else item.text()

    def _display_time_values(self, values_in_seconds: list[float], unit: str) -> list[float]:
        """Convierte tiempos internos en segundos a la unidad visible elegida."""
        if unit == "s":
            factor = 1.0
        elif unit == "min":
            factor = 1.0 / 60.0
        else:
            factor = 1.0 / 3600.0
        return [value * factor for value in values_in_seconds]

    def _display_concentration_values(self, values_in_si: list[float], unit: str) -> list[float]:
        """Convierte concentraciones internas a la unidad visible del usuario."""
        if unit == "mol/L":
            return [value / 1000.0 for value in values_in_si]
        return list(values_in_si)

    def _display_temperature_values(self, values_in_kelvin: list[float], unit: str) -> list[float]:
        """Convierte temperaturas internas en kelvin a la unidad visible elegida."""
        if unit == "C":
            return [value - 273.15 for value in values_in_kelvin]
        return list(values_in_kelvin)

    def _set_results_alert(
        self,
        text: str,
        level: str = "info",
        visible: bool = True,
    ) -> None:
        """Actualiza la banda de alerta del panel de resultados."""
        self.results_alert.setText(text)
        self.results_alert.setVisible(visible and bool(text.strip()))
        self.results_alert.setProperty("alertState", level)
        self.results_alert.style().unpolish(self.results_alert)
        self.results_alert.style().polish(self.results_alert)
        self.results_alert.update()
