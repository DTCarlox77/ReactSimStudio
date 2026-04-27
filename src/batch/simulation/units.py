from __future__ import annotations

"""
Centraliza las conversiones de unidades hacia el sistema interno del simulador.

Todas las magnitudes que entran desde la interfaz o desde archivos `.reactsim`
se convierten aqué antes de construir el `SimulationCase`. De esta manera, el
motor numérico trabaja siempre con un contrato homogéneo en SI.
"""

import math


GAS_CONSTANT = 8.314462618
SI_RATE_UNIT = "SI coherente"


class UnitConversionError(ValueError):
    """Error para unidades no soportadas o incompatibles con el problema."""


def convert_concentration(value: float, unit: str) -> float:
    """Convierte concentraciones al sistema base mol/m^3."""
    if unit == "mol/m^3":
        return value
    if unit == "mol/L":
        return value * 1000.0
    raise UnitConversionError(f"Unidad de concentración no soportada: {unit}")


def convert_volume(value: float, unit: str) -> float:
    """Convierte volumen a m^3."""
    if unit == "m^3":
        return value
    if unit == "L":
        return value / 1000.0
    raise UnitConversionError(f"Unidad de volumen no soportada: {unit}")


def convert_time(value: float, unit: str) -> float:
    """Convierte tiempo a segundos."""
    if unit == "s":
        return value
    if unit == "min":
        return value * 60.0
    if unit == "h":
        return value * 3600.0
    raise UnitConversionError(f"Unidad de tiempo no soportada: {unit}")


def convert_temperature(value: float, unit: str) -> float:
    """Convierte temperatura a kelvin."""
    if unit == "K":
        return value
    if unit == "C":
        return value + 273.15
    raise UnitConversionError(f"Unidad de temperatura no soportada: {unit}")


def convert_energy_per_amount(value: float, unit: str) -> float:
    """Convierte energía molar a J/mol."""
    if unit == "J/mol":
        return value
    if unit == "kJ/mol":
        return value * 1000.0
    raise UnitConversionError(f"Unidad de energía no soportada: {unit}")


def convert_density(value: float, unit: str) -> float:
    """Convierte densidad a kg/m^3."""
    if unit == "kg/m^3":
        return value
    raise UnitConversionError(f"Unidad de densidad no soportada: {unit}")


def convert_heat_capacity(value: float, unit: str) -> float:
    """Convierte calor específico a J/kg/K."""
    if unit == "J/kg/K":
        return value
    raise UnitConversionError(f"Unidad de Cp no soportada: {unit}")


def convert_heat_transfer_coefficient(value: float, unit: str) -> float:
    """Convierte el coeficiente global U a W/m^2/K."""
    if unit == "W/m^2/K":
        return value
    raise UnitConversionError(f"Unidad de U no soportada: {unit}")


def convert_area(value: float, unit: str) -> float:
    """Convierte área de transferencia a m^2."""
    if unit == "m^2":
        return value
    raise UnitConversionError(f"Unidad de area no soportada: {unit}")


def convert_rate_constant(value: float, unit: str, total_order: float) -> float:
    """Convierte la constante cinética a la unidad SI coherente con el orden total.

    La unidad de `k` depende del orden global de la reacción. Por ello, esta
    función necesita `total_order` y no solo la unidad seleccionada por el usuario.
    """
    if unit == SI_RATE_UNIT:
        return value

    rounded_order = _rounded_order(total_order)
    if rounded_order == 0:
        if unit == "mol/m^3/s":
            return value
        if unit == "mol/L/s":
            return value * 1000.0
        if unit == "mol/m^3/min":
            return value / 60.0
        if unit == "mol/L/min":
            return value * 1000.0 / 60.0
    elif rounded_order == 1:
        if unit == "1/s":
            return value
        if unit == "1/min":
            return value / 60.0
        if unit == "1/h":
            return value / 3600.0
    elif rounded_order == 2:
        if unit == "m^3/mol/s":
            return value
        if unit == "L/mol/s":
            return value * 1.0e-3
        if unit == "m^3/mol/min":
            return value / 60.0
        if unit == "L/mol/min":
            return value * 1.0e-3 / 60.0
    elif rounded_order == 3:
        if unit == "m^6/mol^2/s":
            return value
        if unit == "L^2/mol^2/s":
            return value * 1.0e-6
        if unit == "m^6/mol^2/min":
            return value / 60.0
        if unit == "L^2/mol^2/min":
            return value * 1.0e-6 / 60.0

    raise UnitConversionError(
        "La unidad de k no es compatible con el orden total de la reacción. "
        "Usa una opción SI coherente o una unidad clásica del orden 0, 1, 2 o 3."
    )


def _rounded_order(total_order: float) -> int | None:
    """Acepta órdenes enteros efectivos y descarta combinaciones incompatibles."""
    rounded = round(total_order)
    if math.isclose(total_order, rounded, abs_tol=1e-9):
        return rounded
    return None
