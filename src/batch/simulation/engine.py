from __future__ import annotations

"""
Resuelve la simulación batch ideal a partir de un caso ya normalizado.

Este módulo contiene la integración numérica, la construcción de la velocidad
de reacción y el postproceso principal de perfiles, conversión y diagnósticos
del solver.
"""

import math
from collections.abc import Callable

import numpy as np
from scipy.integrate import solve_ivp

from batch.simulation.expression import compile_expression
from batch.simulation.models import SimulationCase, SimulationResult
from batch.simulation.units import GAS_CONSTANT
from batch.simulation.validation import resolve_reference_species


class SimulationRuntimeError(RuntimeError):
    """Error de ejecución para problemas físicos o numéricos durante la simulación."""


def simulate_case(case: SimulationCase) -> SimulationResult:
    """Ejecuta el flujo completo de simulación para un caso ya normalizado."""
    warnings: list[str] = []
    rate_function = _build_rate_function(case)
    solution, method_used, warnings, diagnostics = _solve(case, rate_function, warnings)

    if not solution.success:
        raise SimulationRuntimeError(solution.message)

    species_count = len(case.species)
    time = solution.t
    concentrations_matrix = np.maximum(solution.y[:species_count], 0.0)

    if case.thermal.mode == "isothermal":
        temperature = np.full_like(time, case.thermal.initial_temperature, dtype=float)
    else:
        temperature = solution.y[species_count]

    # La interfaz, los reportes y las trazas consumen perfiles por nombre de
    # especie; por eso aqué se transforma la matriz del solver a un diccionario.
    concentrations = {
        species.name: concentrations_matrix[index].tolist()
        for index, species in enumerate(case.species)
    }

    # La velocidad se reconstruye sobre la malla temporal aceptada por solve_ivp
    # para que todos los perfiles reportados queden alineados punto a punto.
    rate_profile = [
        float(
            rate_function(
                current_time,
                concentrations_matrix[:, index],
                float(temperature[index]),
            )
        )
        for index, current_time in enumerate(time)
    ]

    reference_species, limiting_species = resolve_reference_species(case)
    conversion = _conversion_profile(case, concentrations, reference_species)
    recommended_stop_index, recommended_stop_time = _recommend_stop_time(
        time,
        concentrations_matrix,
        None if case.thermal.mode == "isothermal" else temperature,
    )

    heat_generation = None
    heat_removal = None
    if case.thermal.mode != "isothermal":
        # Estas magnitudes se calculan en postproceso porque no necesitan formar
        # parte del estado integrado; solo dependen de r(t) y T(t).
        heat_generation = (
            -case.thermal.heat_of_reaction * case.volume * np.asarray(rate_profile)
        ).tolist()
        if case.thermal.mode == "jacket":
            heat_removal = (
                case.thermal.ua * (temperature - case.thermal.jacket_temperature)
            ).tolist()

    max_temperature_exceeded = False
    max_temperature_time = None
    if case.thermal.mode != "isothermal" and len(temperature) > 0:
        max_temperature_index = int(np.argmax(temperature))
        max_temperature_time = float(time[max_temperature_index])
        if case.thermal.max_permissible_temperature is not None:
            max_temperature_exceeded = bool(
                float(np.max(temperature)) > case.thermal.max_permissible_temperature + 1.0e-9
            )
            if max_temperature_exceeded:
                warnings.append(
                    "La temperatura máxima calculada supera la temperatura máxima permisible configurada."
                )

    return SimulationResult(
        time=time.tolist(),
        concentrations=concentrations,
        temperature=None if case.thermal.mode == "isothermal" else temperature.tolist(),
        conversion=conversion,
        rate=rate_profile,
        heat_generation=heat_generation,
        heat_removal=heat_removal,
        reference_species=reference_species,
        limiting_species=limiting_species,
        solver_method=method_used,
        solver_strategy=case.solver.strategy,
        success=bool(solution.success),
        message=solution.message,
        recommended_stop_time=recommended_stop_time,
        recommended_stop_index=recommended_stop_index,
        max_permissible_temperature=case.thermal.max_permissible_temperature,
        max_temperature_exceeded=max_temperature_exceeded,
        max_temperature_time=max_temperature_time,
        solver_diagnostics=diagnostics,
        warnings=warnings,
    )


def _solve(
    case: SimulationCase,
    rate_function: Callable[[float, np.ndarray, float], float],
    warnings: list[str],
):
    """Integra el sistema dinámico usando el solver elegido o la heurística automática."""
    initial_state = np.array(
        [species.initial_concentration for species in case.species]
        + ([] if case.thermal.mode == "isothermal" else [case.thermal.initial_temperature]),
        dtype=float,
    )
    t_span = (case.solver.t_start, case.solver.t_end)
    t_eval = np.linspace(case.solver.t_start, case.solver.t_end, case.solver.output_points)

    def dynamics(time: float, state: np.ndarray) -> np.ndarray:
        # El solver puede cruzar levemente por debajo de cero debido al error
        # numérico. Aquí se recorta solo para evaluar la cinética y evitar
        # potencias o exponenciales físicamente inconsistentes.
        concentrations = np.maximum(state[: len(case.species)], 0.0)
        temperature = (
            case.thermal.initial_temperature
            if case.thermal.mode == "isothermal"
            else max(float(state[-1]), 1.0e-9)
        )
        rate = rate_function(time, concentrations, temperature)

        derivatives = np.zeros_like(state)
        for index, species in enumerate(case.species):
            # El balance de materia conserva la forma compacta dCi/dt = nu_i * r.
            derivatives[index] = species.stoich_coeff * rate

        if case.thermal.mode != "isothermal":
            heat_transfer = 0.0
            if case.thermal.mode == "jacket":
                # En el modelo con chaqueta, el intercambio se representa con
                # una ley lineal simple basada en la diferencia de temperatura.
                heat_transfer = -case.thermal.ua * (temperature - case.thermal.jacket_temperature)

            heat_generation = -case.thermal.heat_of_reaction * case.volume * rate
            derivatives[-1] = (heat_generation + heat_transfer) / (
                case.thermal.density * case.thermal.heat_capacity * case.volume
            )

        return derivatives

    methods, auto_reason = _auto_methods(case) if case.solver.strategy == "auto" else ([case.solver.method], "")
    if auto_reason:
        warnings.append(auto_reason)

    best_attempt = None
    best_method = methods[0]
    attempted_methods: list[str] = []

    for method in methods:
        attempted_methods.append(method)
        # Cada intento conserva el mismo caso, las mismas tolerancias y la misma
        # malla de salida. Lo único que cambia entre reintentos es el integrador.
        attempt = solve_ivp(
            dynamics,
            t_span=t_span,
            y0=initial_state,
            method=method,
            t_eval=t_eval,
            rtol=case.solver.rtol,
            atol=case.solver.atol,
        )
        best_attempt = attempt
        best_method = method

        if attempt.success:
            # En modo automático se permite una segunda pasada implícita cuando
            # RK45 converge, pero a un costo de evaluaciones que sugiere rigidez.
            if case.solver.strategy == "auto" and method == "RK45":
                threshold = max(4000, case.solver.output_points * 35)
                if attempt.nfev > threshold and len(methods) > 1:
                    warnings.append(
                        "Se detectó una posible rigidez numérica; se repitió la simulación con un método implícito."
                    )
                    continue
            return attempt, method, warnings, _build_diagnostics(attempt, attempted_methods)

        warnings.append(f"El método {method} no convergió: {attempt.message}")

    return best_attempt, best_method, warnings, _build_diagnostics(best_attempt, attempted_methods)


def _auto_methods(case: SimulationCase) -> tuple[list[str], str]:
    """Devuelve el orden de solvers a intentar cuando la estrategia es automática."""
    # La heurística es deliberadamente simple: prioriza métodos implícitos
    # cuando existe acoplamiento térmico o una cinética potencialmente rígida,
    # pero mantiene RK45 como primera opción en casos suaves.
    total_order = sum(case.kinetics.orders.values()) if case.kinetics.mode == "power_law" else None

    if case.thermal.mode != "isothermal":
        return (
            ["Radau", "BDF", "RK45"],
            "Auto-selección: se priorizó un método implícito por acoplamiento térmico del problema.",
        )

    if case.kinetics.use_arrhenius:
        return (
            ["Radau", "RK45", "BDF"],
            "Auto-selección: se priorizó Radau porque la dependencia de Arrhenius puede endurecer la integración.",
        )

    if case.kinetics.mode == "custom":
        return (
            ["Radau", "RK45", "BDF"],
            "Auto-selección: la cinética personalizada se resolvió priorizando un método robusto.",
        )

    if total_order is not None and total_order >= 2.0:
        return (
            ["RK45", "Radau", "BDF"],
            "Auto-selección: se inicia con RK45 y se mantiene respaldo implícito por no linealidad de la cinética.",
        )

    return (["RK45", "Radau", "BDF"], "Auto-selección: se priorizó RK45 para un caso no rígido.")


def _build_diagnostics(solution, attempted_methods: list[str]) -> dict[str, int | float | str | None]:
    """Normaliza los metadatos del solver para interfaz, reportes y trazas."""
    if solution is None:
        return {
            "attempted_methods": ", ".join(attempted_methods),
            "nfev": None,
            "njev": None,
            "nlu": None,
        }

    return {
        "attempted_methods": ", ".join(attempted_methods),
        "nfev": int(getattr(solution, "nfev", 0)),
        "njev": None if getattr(solution, "njev", None) is None else int(solution.njev),
        "nlu": None if getattr(solution, "nlu", None) is None else int(solution.nlu),
    }


def _build_rate_function(case: SimulationCase) -> Callable[[float, np.ndarray, float], float]:
    """Construye la función escalar de velocidad r(t, C, T) del caso normalizado."""
    species_names = case.species_names

    if case.kinetics.mode == "custom":
        compiled = compile_expression(case.kinetics.custom_expression, set(species_names) | {"t", "T", "R"})

        def custom_rate(time: float, concentrations: np.ndarray, temperature: float) -> float:
            # La expresión personalizada siempre se evalúa con símbolos físicos
            # explícitos para que el usuario no dependa del orden interno del estado.
            symbol_table = {
                name: float(max(concentrations[index], 0.0))
                for index, name in enumerate(species_names)
            }
            symbol_table.update({"t": time, "T": temperature, "R": GAS_CONSTANT})
            value = compiled.evaluate(symbol_table)
            if not math.isfinite(value):
                raise SimulationRuntimeError("La expresión cinética produjo un valor no finito.")
            if value < -1.0e-12:
                raise SimulationRuntimeError(
                    "La expresión cinética produjo una velocidad negativa no compatible con una reacción irreversible."
                )
            return max(value, 0.0)

        return custom_rate

    def power_law_rate(_: float, concentrations: np.ndarray, temperature: float) -> float:
        # En ley de potencia, k puede ser constante o recalcularse en cada
        # evaluación si la cinética usa dependencia de Arrhenius.
        if case.kinetics.use_arrhenius:
            k_value = case.kinetics.pre_exponential_factor * math.exp(
                -case.kinetics.activation_energy / (GAS_CONSTANT * temperature)
            )
        else:
            k_value = case.kinetics.rate_constant

        rate = float(k_value)
        for index, species_name in enumerate(species_names):
            order = case.kinetics.orders.get(species_name, 0.0)
            if math.isclose(order, 0.0, abs_tol=1.0e-12):
                continue
            rate *= max(float(concentrations[index]), 0.0) ** order

        if not math.isfinite(rate):
            raise SimulationRuntimeError("La velocidad de reacción se volvió no finita.")
        return max(rate, 0.0)

    return power_law_rate


def _conversion_profile(
    case: SimulationCase,
    concentrations: dict[str, list[float]],
    reference_species: str,
) -> list[float]:
    """Calcula la conversión usando la especie de referencia seleccionada."""
    initial_concentration = next(
        species.initial_concentration
        for species in case.species
        if species.name == reference_species
    )
    if math.isclose(initial_concentration, 0.0, abs_tol=1.0e-15):
        return [0.0 for _ in concentrations[reference_species]]

    return [
        max(0.0, min(1.5, (initial_concentration - value) / initial_concentration))
        for value in concentrations[reference_species]
    ]


def _recommend_stop_time(
    time: np.ndarray,
    concentrations_matrix: np.ndarray,
    temperature: np.ndarray | None,
) -> tuple[int | None, float | None]:
    """Sugiere un tiempo práctico de parada cuando los perfiles entran en meseta.

    No intenta imponer un criterio termodinámico estricto. La idea es ofrecer
    una referencia operativa para interfaz y reportes basada en la proximidad
    de las variables seguidas respecto a sus valores finales.
    """
    if time.size == 0:
        return None, None

    tracked_profiles = [np.asarray(row, dtype=float) for row in concentrations_matrix]
    if temperature is not None:
        tracked_profiles.append(np.asarray(temperature, dtype=float))

    if not tracked_profiles:
        return 0, float(time[0])

    normalized_remaining_profiles: list[np.ndarray] = []
    for profile in tracked_profiles:
        # Cada perfil se escala con su propia variación para poder comparar
        # concentraciones y temperatura mediante un mismo umbral relativo.
        total_span = max(
            float(np.max(profile) - np.min(profile)),
            abs(float(profile[0])),
            abs(float(profile[-1])),
            1.0e-9,
        )
        normalized_remaining_profiles.append(np.abs(profile - profile[-1]) / total_span)

    remaining_envelope = np.maximum.reduce(normalized_remaining_profiles)
    threshold = 0.03
    eligible_indices = np.where(remaining_envelope <= threshold)[0]
    recommended_index = int(eligible_indices[0]) if eligible_indices.size else int(time.size - 1)
    return recommended_index, float(time[recommended_index])
