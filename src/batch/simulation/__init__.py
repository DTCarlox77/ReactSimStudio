"""
Punto de acceso público del núcleo de simulación.

Aquí se reexportan las estructuras y funciones que la interfaz necesita usar
sin depender del archivo interno donde vive cada responsabilidad.
"""

from batch.simulation.engine import SimulationRuntimeError, simulate_case
from batch.simulation.models import (
    KineticsInput,
    QuantityInput,
    SimulationCase,
    SimulationInput,
    SimulationResult,
    SolverInput,
    SpeciesInput,
    ThermalInput,
)
from batch.simulation.validation import ValidationError, normalize_case, resolve_reference_species

__all__ = [
    "KineticsInput",
    "QuantityInput",
    "SimulationCase",
    "SimulationInput",
    "SimulationResult",
    "SimulationRuntimeError",
    "SolverInput",
    "SpeciesInput",
    "ThermalInput",
    "ValidationError",
    "normalize_case",
    "resolve_reference_species",
    "simulate_case",
]
