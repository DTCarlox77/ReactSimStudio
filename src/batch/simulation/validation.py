from __future__ import annotations

"""
Normaliza entradas y valida que un caso batch sea físicamente coherente.

Este módulo convierte las entradas de la interfaz a unidades internas en SI,
acumula errores de consistencia y construye el `SimulationCase` que después
usa el motor numérico.
"""

import math
import re

from batch.simulation.expression import ExpressionError, compile_expression
from batch.simulation.models import (
    KineticsConfig,
    SimulationCase,
    SimulationInput,
    SolverConfig,
    Species,
    ThermalConfig,
)
from batch.simulation.units import (
    GAS_CONSTANT,
    UnitConversionError,
    convert_area,
    convert_concentration,
    convert_density,
    convert_energy_per_amount,
    convert_heat_capacity,
    convert_heat_transfer_coefficient,
    convert_rate_constant,
    convert_temperature,
    convert_time,
    convert_volume,
)


SPECIES_PATTERN = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")


class ValidationError(ValueError):
    """Agrupa todos los problemas detectados al validar un caso de simulación."""

    def __init__(self, issues: list[str]) -> None:
        self.issues = issues
        super().__init__("\n".join(issues))


def normalize_case(case_input: SimulationInput) -> SimulationCase:
    """Convierte un `SimulationInput` a un `SimulationCase` coherente y en SI."""
    issues: list[str] = []
    species = _normalize_species(case_input, issues)
    volume = _convert("volumen", case_input.volume, convert_volume, issues)

    reference_species = case_input.reference_species or None
    reactant_names = {species_item.name for species_item in species if species_item.stoich_coeff < 0.0}
    if reference_species is not None and reference_species not in reactant_names:
        issues.append("La especie de referencia debe ser un reactivo presente en la tabla.")

    # La validación se hace por capas para reportar varios problemas en una sola
    # pasada y no obligar al usuario a corregir un error por vez.
    solver = _normalize_solver(case_input, issues)
    thermal = _normalize_thermal(case_input, issues)
    kinetics = _normalize_kinetics(case_input, species, thermal.initial_temperature, solver.t_start, issues)

    if not species:
        issues.append("Debes definir al menos una especie.")

    if not any(species_item.stoich_coeff < 0.0 for species_item in species):
        issues.append("Se requiere al menos un reactivo con coeficiente estequiométrico negativo.")
    if not any(species_item.stoich_coeff > 0.0 for species_item in species):
        issues.append("Se requiere al menos un producto con coeficiente estequiométrico positivo.")
    if not any(
        species_item.stoich_coeff < 0.0 and species_item.initial_concentration > 0.0
        for species_item in species
    ):
        issues.append("Al menos un reactivo debe iniciar con concentración positiva.")

    if issues:
        raise ValidationError(issues)

    return SimulationCase(
        title=case_input.title.strip() or "Caso batch ideal",
        volume=volume,
        reference_species=reference_species,
        species=species,
        kinetics=kinetics,
        thermal=thermal,
        solver=solver,
    )


def resolve_reference_species(case: SimulationCase) -> tuple[str, str]:
    """Determina la especie de referencia efectiva y el reactivo limitante.

    Si el usuario no fijó una especie de referencia, el simulador usa el
    reactivo limitante estimado a partir de concentración inicial y estequiometría.
    """
    limiting = min(
        case.reactants,
        key=lambda species: species.initial_concentration / abs(species.stoich_coeff),
    )
    return case.reference_species or limiting.name, limiting.name


def _normalize_species(case_input: SimulationInput, issues: list[str]) -> list[Species]:
    """Valida la tabla de especies y construye la representación interna."""
    species: list[Species] = []
    seen_names: set[str] = set()

    for index, raw_species in enumerate(case_input.species, start=1):
        name = raw_species.name.strip()
        if not name:
            continue
        if not SPECIES_PATTERN.match(name):
            issues.append(
                f"Especie fila {index}: usa nombres tipo A, B, P o A1, sin espacios ni símbolos."
            )
            continue
        if name in seen_names:
            issues.append(f"La especie {name} está repetida.")
            continue
        seen_names.add(name)

        if math.isclose(raw_species.stoich_coeff, 0.0, abs_tol=1e-12):
            issues.append(f"La especie {name} no puede tener coeficiente estequiométrico cero.")
            continue

        concentration = _convert(
            f"concentración inicial de {name}",
            raw_species.initial_concentration,
            convert_concentration,
            issues,
        )
        if concentration is None:
            continue
        if concentration < 0.0:
            issues.append(f"La concentración inicial de {name} no puede ser negativa.")
            continue

        species.append(
            Species(
                name=name,
                stoich_coeff=float(raw_species.stoich_coeff),
                initial_concentration=concentration,
            )
        )

    return species


def _normalize_solver(case_input: SimulationInput, issues: list[str]) -> SolverConfig:
    """Valida el horizonte temporal y las tolerancias del integrador."""
    t_start = _convert("tiempo inicial", case_input.solver.t_start, convert_time, issues)
    t_end = _convert("tiempo final", case_input.solver.t_end, convert_time, issues)

    if t_start is None:
        t_start = 0.0
    if t_end is None:
        t_end = 0.0

    if t_end <= t_start:
        issues.append("El tiempo final debe ser mayor que el tiempo inicial.")
    if case_input.solver.output_points < 2:
        issues.append("Debes solicitar al menos 2 puntos de salida.")
    if case_input.solver.table_output_rows < 2:
        issues.append("Debes solicitar al menos 2 filas visibles en la tabla.")
    if case_input.solver.table_output_rows > 5000:
        issues.append("Las filas visibles en la tabla no pueden superar 5000.")
    if case_input.solver.rtol <= 0.0 or case_input.solver.atol <= 0.0:
        issues.append("Las tolerancias numéricas deben ser positivas.")

    return SolverConfig(
        strategy=case_input.solver.strategy,
        method=case_input.solver.method,
        t_start=t_start,
        t_end=t_end,
        output_points=case_input.solver.output_points,
        table_output_rows=case_input.solver.table_output_rows,
        rtol=case_input.solver.rtol,
        atol=case_input.solver.atol,
    )


def _normalize_thermal(
    case_input: SimulationInput,
    issues: list[str],
) -> ThermalConfig:
    """Normaliza los parámetros del balance de energía según el modo térmico."""
    initial_temperature = _convert(
        "temperatura inicial",
        case_input.thermal.initial_temperature,
        convert_temperature,
        issues,
    )
    if initial_temperature is None:
        initial_temperature = 298.15
    if initial_temperature <= 0.0:
        issues.append("La temperatura inicial debe estar por encima de 0 K.")

    max_permissible_temperature = _convert_optional(
        "temperatura máxima permisible",
        case_input.thermal.max_permissible_temperature,
        convert_temperature,
        issues,
    )
    if max_permissible_temperature is not None and max_permissible_temperature <= 0.0:
        issues.append("La temperatura máxima permisible debe estar por encima de 0 K.")

    mode = case_input.thermal.mode
    if mode == "isothermal":
        # En modo isotérmico solo se conserva la temperatura inicial y, si fue
        # definida, la temperatura máxima permisible como criterio de reporte.
        return ThermalConfig(
            mode=mode,
            initial_temperature=initial_temperature,
            max_permissible_temperature=max_permissible_temperature,
        )

    heat_of_reaction = _convert(
        "calor de reacción",
        case_input.thermal.heat_of_reaction,
        convert_energy_per_amount,
        issues,
    )
    density = _convert("densidad", case_input.thermal.density, convert_density, issues)
    heat_capacity = _convert(
        "calor específico",
        case_input.thermal.heat_capacity,
        convert_heat_capacity,
        issues,
    )

    if density is None or density <= 0.0:
        issues.append("La densidad debe ser positiva para el modo no isotérmico.")
    if heat_capacity is None or heat_capacity <= 0.0:
        issues.append("El calor específico debe ser positivo para el modo no isotérmico.")

    coefficient = 0.0
    area = 0.0
    jacket_temperature = None

    if mode == "jacket":
        # Solo el modo con chaqueta requiere U, A y temperatura externa.
        coefficient = _convert(
            "coeficiente U",
            case_input.thermal.heat_transfer_coefficient,
            convert_heat_transfer_coefficient,
            issues,
        ) or 0.0
        area = _convert("área A", case_input.thermal.heat_transfer_area, convert_area, issues) or 0.0
        jacket_temperature = _convert(
            "temperatura de chaqueta",
            case_input.thermal.jacket_temperature,
            convert_temperature,
            issues,
        )
        if coefficient <= 0.0 or area <= 0.0:
            issues.append("El modo con chaqueta requiere U y A positivos.")
        if jacket_temperature is None or jacket_temperature <= 0.0:
            issues.append("La temperatura de chaqueta debe estar por encima de 0 K.")

    return ThermalConfig(
        mode=mode,
        initial_temperature=initial_temperature,
        max_permissible_temperature=max_permissible_temperature,
        heat_of_reaction=heat_of_reaction,
        density=density,
        heat_capacity=heat_capacity,
        heat_transfer_coefficient=coefficient,
        heat_transfer_area=area,
        jacket_temperature=jacket_temperature,
    )


def _normalize_kinetics(
    case_input: SimulationInput,
    species: list[Species],
    initial_temperature: float,
    initial_time: float,
    issues: list[str],
) -> KineticsConfig:
    """Normaliza la cinética y verifica que su definición sea operable."""
    kinetics_input = case_input.kinetics

    if kinetics_input.mode == "custom":
        expression = kinetics_input.custom_expression.strip()
        if not expression:
            issues.append("Debes escribir una expresión cinética en el modo personalizado.")
            expression = "0.0"
        _validate_custom_expression(expression, species, initial_temperature, initial_time, issues)
        return KineticsConfig(
            mode="custom",
            use_arrhenius=False,
            rate_constant=None,
            pre_exponential_factor=None,
            activation_energy=None,
            orders={},
            custom_expression=expression,
        )

    orders: dict[str, float] = {}
    for species_item in species:
        # Si el usuario no especifica el orden de una especie, se asume cero.
        raw_order = kinetics_input.orders.get(species_item.name, 0.0)
        if raw_order < 0.0:
            issues.append(f"El orden de reacción de {species_item.name} no puede ser negativo.")
        orders[species_item.name] = float(raw_order)

    total_order = sum(orders.values())

    rate_constant = None
    pre_exponential_factor = None
    activation_energy = None

    if kinetics_input.use_arrhenius:
        pre_exponential_factor = _convert_rate_constant(
            "k0", kinetics_input.pre_exponential_factor, total_order, issues
        )
        activation_energy = _convert(
            "energía de activación",
            kinetics_input.activation_energy,
            convert_energy_per_amount,
            issues,
        )
        if activation_energy is None or activation_energy < 0.0:
            issues.append("La energía de activación debe ser mayor o igual que cero.")
    else:
        rate_constant = _convert_rate_constant("k", kinetics_input.rate_constant, total_order, issues)
        if rate_constant is None or rate_constant < 0.0:
            issues.append("La constante cinética k debe ser mayor o igual que cero.")

    return KineticsConfig(
        mode="power_law",
        use_arrhenius=kinetics_input.use_arrhenius,
        rate_constant=rate_constant,
        pre_exponential_factor=pre_exponential_factor,
        activation_energy=activation_energy,
        orders=orders,
        custom_expression="",
    )


def _validate_custom_expression(
    expression: str,
    species: list[Species],
    initial_temperature: float,
    initial_time: float,
    issues: list[str],
) -> None:
    """Prueba la expresión cinética con el estado inicial antes de simular."""
    symbols = {species_item.name for species_item in species}
    symbols.update({"t", "T", "R"})

    try:
        compiled = compile_expression(expression, symbols)
        # La expresión se prueba con el estado inicial para detectar desde la
        # validación errores de dominio, divisiones por cero o velocidades no físicas.
        value = compiled.evaluate(
            {
                species_item.name: species_item.initial_concentration
                for species_item in species
            }
            | {"t": initial_time, "T": initial_temperature, "R": GAS_CONSTANT}
        )
    except (ExpressionError, ValueError, ZeroDivisionError, OverflowError) as exc:
        issues.append(f"La expresión personalizada no pudo validarse: {exc}")
        return

    if not math.isfinite(value):
        issues.append("La expresión personalizada debe devolver un valor finito.")
    elif value < 0.0:
        issues.append("La expresión personalizada debe representar una velocidad irreversible no negativa.")


def _convert(
    label: str,
    quantity,
    converter,
    issues: list[str],
):
    """Convierte una cantidad obligatoria y reporta errores de forma uniforme."""
    if quantity is None:
        issues.append(f"Falta definir {label}.")
        return None

    try:
        return converter(quantity.value, quantity.unit)
    except UnitConversionError as exc:
        issues.append(str(exc))
    except (TypeError, ValueError):
        issues.append(f"El valor de {label} no es numérico.")
    return None


def _convert_optional(
    label: str,
    quantity,
    converter,
    issues: list[str],
):
    """Convierte una cantidad opcional sin forzar su presencia en el caso."""
    if quantity is None:
        return None

    try:
        return converter(quantity.value, quantity.unit)
    except UnitConversionError as exc:
        issues.append(str(exc))
    except (TypeError, ValueError):
        issues.append(f"El valor de {label} no es numérico.")
    return None


def _convert_rate_constant(
    label: str,
    quantity,
    total_order: float,
    issues: list[str],
):
    """Convierte `k` o `k0` usando el orden global para determinar la unidad SI."""
    if quantity is None:
        issues.append(f"Falta definir {label}.")
        return None
    try:
        return convert_rate_constant(quantity.value, quantity.unit, total_order)
    except UnitConversionError as exc:
        issues.append(str(exc))
    except (TypeError, ValueError):
        issues.append(f"El valor de {label} no es numérico.")
    return None
