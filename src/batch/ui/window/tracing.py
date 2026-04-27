from __future__ import annotations

"""
Construye la traza textual que ReactSim muestra en la consola interna.

Estas funciones no simulan ni validan el caso; su responsabilidad es traducir
lo que ya hizo el programa a un relato técnico legible para el usuario y útil
para reportes, depuración y documentación del cálculo.
"""

from batch.simulation.models import SimulationCase, SimulationInput, SimulationResult
from batch.simulation.units import GAS_CONSTANT


def build_calculation_trace(
    simulation_input: SimulationInput,
    case: SimulationCase,
    result: SimulationResult,
) -> str:
    """Genera la traza detallada de un caso resuelto con éxito."""
    lines: list[str] = []
    lines.append("ReactSim Calculation Console - - - - - - - - - - - - - - - - - -")
    lines.append("")
    lines.append("[1] Caso recibido desde la interfaz")
    lines.append(f"Título: {simulation_input.title or 'Caso batch ideal'}")
    lines.append(f"Modo térmico: {simulation_input.thermal.mode}")
    lines.append(f"Volumen ingresado: {simulation_input.volume.value} {simulation_input.volume.unit}")
    lines.append(
        f"Tiempo de simulación: {simulation_input.solver.t_start.value} {simulation_input.solver.t_start.unit}"
        f" -> {simulation_input.solver.t_end.value} {simulation_input.solver.t_end.unit}"
    )
    lines.append("")
    lines.append("[2] Normalización a SI")
    lines.append(f"Volumen normalizado: {case.volume:.6g} m^3")
    lines.append(f"Tiempo inicial normalizado: {case.solver.t_start:.6g} s")
    lines.append(f"Tiempo final normalizado: {case.solver.t_end:.6g} s")
    lines.append(f"Temperatura inicial normalizada: {case.thermal.initial_temperature:.6g} K")
    for raw_species, normalized_species in zip(simulation_input.species, case.species, strict=False):
        lines.append(
            f"Concentración inicial {normalized_species.name}: "
            f"{raw_species.initial_concentration.value} {raw_species.initial_concentration.unit}"
            f" -> {normalized_species.initial_concentration:.6g} mol/m^3"
        )
    if case.kinetics.mode == "power_law":
        if case.kinetics.use_arrhenius:
            lines.append(
                f"k0 normalizado: {case.kinetics.pre_exponential_factor:.6g} [SI coherente según orden]"
            )
            lines.append(
                f"Ea normalizada: {case.kinetics.activation_energy:.6g} J/mol"
            )
        else:
            lines.append(
                f"k normalizada: {case.kinetics.rate_constant:.6g} [SI coherente según orden]"
            )
    lines.append("")
    lines.append("[3] Modelo aplicado")
    lines.append("Balance de materia por especie: dC_i/dt = nu_i * r")
    lines.append(f"Vector de estado: {', '.join(case.species_names)}" + (", T" if case.thermal.mode != "isothermal" else ""))
    if case.kinetics.mode == "custom":
        lines.append("Cinética: expresión personalizada validada por AST")
        lines.append(f"Expresión utilizada: {case.kinetics.custom_expression}")
    else:
        order_terms = []
        for name in case.species_names:
            order = case.kinetics.orders.get(name, 0.0)
            if abs(order) > 1.0e-12:
                order_terms.append(f"{name}^{order:.6g}")
        rate_expression = " * ".join(order_terms) if order_terms else "1"
        if case.kinetics.use_arrhenius:
            lines.append(
                "Cinética: r = k0 * exp(-Ea / (R * T)) * " + rate_expression
            )
        else:
            lines.append("Cinética: r = k * " + rate_expression)
    if case.thermal.mode == "isothermal":
        lines.append("Balance de energía: modo isotérmico, T = constante.")
    elif case.thermal.mode == "adiabatic":
        lines.append(
            "Balance de energía: dT/dt = (-DeltaHr * V * r) / (rho * Cp * V)"
        )
    else:
        lines.append(
            "Balance de energía: dT/dt = (-DeltaHr * V * r - UA * (T - Tc)) / (rho * Cp * V)"
        )
        lines.append(f"UA calculado: {case.thermal.ua:.6g} W/K")
        lines.append(f"Tc usada: {case.thermal.jacket_temperature:.6g} K")
    if case.thermal.max_permissible_temperature is not None:
        lines.append(
            f"TMP configurada: {case.thermal.max_permissible_temperature:.6g} K"
        )
    lines.append(f"R usada por Arrhenius: {GAS_CONSTANT:.9g} J/mol/K")
    lines.append("")
    lines.append("[4] Estrategia numérica")
    lines.append(f"Estrategia del solver: {case.solver.strategy}")
    lines.append(f"Método final: {result.solver_method}")
    lines.append(
        "Métodos intentados: "
        + str(result.solver_diagnostics.get("attempted_methods", result.solver_method))
    )
    lines.append(f"rtol = {case.solver.rtol:.3g}")
    lines.append(f"atol = {case.solver.atol:.3g}")
    lines.append(f"Puntos de salida: {case.solver.output_points}")
    lines.append(f"Filas visibles en tabla: {case.solver.table_output_rows}")
    lines.append(f"nfev = {result.solver_diagnostics.get('nfev', '--')}")
    if result.solver_diagnostics.get("njev") is not None:
        lines.append(f"njev = {result.solver_diagnostics['njev']}")
    if result.solver_diagnostics.get("nlu") is not None:
        lines.append(f"nlu = {result.solver_diagnostics['nlu']}")
    lines.append("")
    lines.append("[5] Resultados principales")
    lines.append(f"Especie de referencia: {result.reference_species}")
    lines.append(f"Reactivo limitante: {result.limiting_species}")
    lines.append(f"Conversión final: {result.conversion[-1]:.6f}")
    lines.append(f"Velocidad final: {result.rate[-1]:.6g} SI")
    if result.recommended_stop_time is not None:
        lines.append(f"Tiempo recomendado de parada: {result.recommended_stop_time:.6g} s")
    for species_name, values in result.concentrations.items():
        lines.append(
            f"Concentración final {species_name}: {values[-1]:.6g} mol/m^3"
        )
    if result.temperature is None:
        lines.append(
            f"Temperatura final: {case.thermal.initial_temperature:.6g} K (isotérmico)"
        )
    else:
        lines.append(f"Temperatura final: {result.temperature[-1]:.6g} K")
        if result.max_permissible_temperature is not None:
            lines.append(
                f"Temperatura máxima permisible: {result.max_permissible_temperature:.6g} K"
            )
            lines.append(
                "Cumplimiento TMP: NO"
                if result.max_temperature_exceeded
                else "Cumplimiento TMP: SI"
            )
    if result.heat_generation is not None:
        lines.append(f"Calor generado final: {result.heat_generation[-1]:.6g} W")
    if result.heat_removal is not None:
        lines.append(f"Calor retirado final: {result.heat_removal[-1]:.6g} W")
    lines.append("")
    lines.append("[6] Mensajes del solver")
    lines.append(result.message)
    if result.warnings:
        lines.append("")
        lines.append("Advertencias:")
        lines.extend(f"- {warning}" for warning in result.warnings)
    else:
        lines.append("Sin advertencias internas.")
    return "\n".join(lines)


def build_validation_trace(issues: list[str]) -> str:
    """Genera la traza mostrada cuando el caso falla durante validación."""
    lines = [
        "ReactSim Calculation Console - - - - - - - - - - - - - - - - - -",
        "",
        "[1] La simulación no pudo completarse.",
        "Se detectaron problemas de validación antes de construir el caso numérico.",
        "",
        "[2] Campos o condiciones a corregir",
    ]
    lines.extend(f"- {issue}" for issue in issues)
    lines.append("")
    lines.append("[3] Resultado")
    lines.append("No se generó un problema IVP valido para integración.")
    return "\n".join(lines)


def build_runtime_error_trace(message: str) -> str:
    """Genera la traza mostrada cuando la integración falla en tiempo de ejecución."""
    return "\n".join(
        [
            "ReactSim Calculation Console - - - - - - - - - - - - - - - - - -",
            "",
            "[1] La simulación se detuvo durante la integración numérica.",
            "",
            "[2] Mensaje reportado por el motor",
            message,
            "",
            "[3] Resultado",
            "Revisa la formulación física del caso, la cinética y los parámetros térmicos.",
        ]
    )
