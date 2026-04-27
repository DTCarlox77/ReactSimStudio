from __future__ import annotations

"""
Define las estructuras de datos compartidas por el núcleo de simulación.

El módulo distingue tres niveles de representación:

1. Entradas crudas provenientes de la interfaz o de archivos de caso.
2. Configuraciones ya normalizadas a unidades internas del SI.
3. Resultados listos para interfaz, reportes y trazas.
"""

from dataclasses import dataclass, field
from typing import Literal


SolverMethod = Literal["RK45", "Radau", "BDF"]
SolverStrategy = Literal["auto", "manual"]
ThermalMode = Literal["isothermal", "adiabatic", "jacket"]
KineticsMode = Literal["power_law", "custom"]


@dataclass(slots=True)
class QuantityInput:
    """Cantidad física expresada todavía en la unidad elegida por el usuario."""

    value: float
    unit: str


@dataclass(slots=True)
class SpeciesInput:
    """Definición de una especie antes de normalizar el caso."""

    name: str
    stoich_coeff: float
    initial_concentration: QuantityInput


@dataclass(slots=True)
class KineticsInput:
    """Parámetros cinéticos de entrada antes de convertirlos a SI."""

    mode: KineticsMode = "power_law"
    use_arrhenius: bool = False
    rate_constant: QuantityInput | None = None
    pre_exponential_factor: QuantityInput | None = None
    activation_energy: QuantityInput | None = None
    orders: dict[str, float] = field(default_factory=dict)
    custom_expression: str = ""


@dataclass(slots=True)
class ThermalInput:
    """Parámetros térmicos de entrada para los distintos modos de operación."""

    mode: ThermalMode = "isothermal"
    initial_temperature: QuantityInput = field(
        default_factory=lambda: QuantityInput(298.15, "K")
    )
    max_permissible_temperature: QuantityInput | None = None
    heat_of_reaction: QuantityInput | None = None
    density: QuantityInput | None = None
    heat_capacity: QuantityInput | None = None
    heat_transfer_coefficient: QuantityInput | None = None
    heat_transfer_area: QuantityInput | None = None
    jacket_temperature: QuantityInput | None = None


@dataclass(slots=True)
class SolverInput:
    """Configuración del integrador numérico antes de la validación."""

    strategy: SolverStrategy = "auto"
    method: SolverMethod = "RK45"
    t_start: QuantityInput = field(default_factory=lambda: QuantityInput(0.0, "s"))
    t_end: QuantityInput = field(default_factory=lambda: QuantityInput(10.0, "s"))
    output_points: int = 250
    table_output_rows: int = 20
    rtol: float = 1e-6
    atol: float = 1e-9


@dataclass(slots=True)
class SimulationInput:
    """Contrato completo de entrada para construir un caso de simulación."""

    title: str
    volume: QuantityInput
    reference_species: str | None
    species: list[SpeciesInput]
    kinetics: KineticsInput
    thermal: ThermalInput
    solver: SolverInput


@dataclass(slots=True)
class Species:
    """Especie ya validada y convertida a unidades internas del simulador."""

    name: str
    stoich_coeff: float
    initial_concentration: float


@dataclass(slots=True)
class KineticsConfig:
    """Configuración cinética lista para ser usada por el motor numérico."""

    mode: KineticsMode
    use_arrhenius: bool
    rate_constant: float | None
    pre_exponential_factor: float | None
    activation_energy: float | None
    orders: dict[str, float]
    custom_expression: str


@dataclass(slots=True)
class ThermalConfig:
    """Configuración térmica normalizada en unidades internas coherentes."""

    mode: ThermalMode
    initial_temperature: float
    max_permissible_temperature: float | None = None
    heat_of_reaction: float | None = None
    density: float | None = None
    heat_capacity: float | None = None
    heat_transfer_coefficient: float = 0.0
    heat_transfer_area: float = 0.0
    jacket_temperature: float | None = None

    @property
    def ua(self) -> float:
        """Agrupa U y A porque el balance de energía usa esa magnitud compuesta."""
        return self.heat_transfer_coefficient * self.heat_transfer_area


@dataclass(slots=True)
class SolverConfig:
    """Configuración del solver después de validar tiempos y tolerancias."""

    strategy: SolverStrategy
    method: SolverMethod
    t_start: float
    t_end: float
    output_points: int
    table_output_rows: int
    rtol: float
    atol: float


@dataclass(slots=True)
class SimulationCase:
    """Caso completamente normalizado y listo para entrar al motor numérico."""

    title: str
    volume: float
    reference_species: str | None
    species: list[Species]
    kinetics: KineticsConfig
    thermal: ThermalConfig
    solver: SolverConfig

    @property
    def species_names(self) -> list[str]:
        """Nombres de especie en el mismo orden usado por el vector de estado."""
        return [species.name for species in self.species]

    @property
    def reactants(self) -> list[Species]:
        """Subconjunto de especies con coeficiente estequiométrico negativo."""
        return [species for species in self.species if species.stoich_coeff < 0.0]

    @property
    def products(self) -> list[Species]:
        """Subconjunto de especies con coeficiente estequiométrico positivo."""
        return [species for species in self.species if species.stoich_coeff > 0.0]


@dataclass(slots=True)
class SimulationResult:
    """Salida consolidada de la simulación para interfaz, exportaciones y trazas."""

    time: list[float]
    concentrations: dict[str, list[float]]
    temperature: list[float] | None
    conversion: list[float]
    rate: list[float]
    heat_generation: list[float] | None
    heat_removal: list[float] | None
    reference_species: str
    limiting_species: str
    solver_method: str
    solver_strategy: str
    success: bool
    message: str
    recommended_stop_time: float | None = None
    recommended_stop_index: int | None = None
    max_permissible_temperature: float | None = None
    max_temperature_exceeded: bool = False
    max_temperature_time: float | None = None
    solver_diagnostics: dict[str, int | float | str | None] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
