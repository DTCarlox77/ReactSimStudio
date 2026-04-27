from __future__ import annotations

"""
Serializa y reconstruye casos de ReactSim en formato JSON con extensión `.reactsim`.

Este módulo conserva el contrato de persistencia del simulador: qué campos se
guardan, cómo se versionan y cómo se reconstruyen las entradas para volver a
simular un caso sin depender de la interfaz gráfica.
"""

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from batch.simulation.models import (
    KineticsInput,
    QuantityInput,
    SimulationInput,
    SolverInput,
    SpeciesInput,
    ThermalInput,
)


CASE_FILE_FORMAT = "reactsim.case"
CASE_FILE_VERSION = 1
CASE_FILE_EXTENSION = ".reactsim"


class CaseFileError(ValueError):
    """Error asociado a lectura, formato o contenido de archivos `.reactsim`."""


def save_case_file(
    simulation_input: SimulationInput,
    destination: Path,
    metadata: dict[str, Any] | None = None,
) -> None:
    """Guarda un caso de simulación en el formato propio del proyecto."""
    payload = {
        "format": CASE_FILE_FORMAT,
        "version": CASE_FILE_VERSION,
        "metadata": {
            "app": "ReactSim",
            "saved_at": datetime.now(timezone.utc).isoformat(),
            **(metadata or {}),
        },
        "simulation_input": _simulation_input_to_dict(simulation_input),
    }
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def load_case_file(source: Path) -> tuple[SimulationInput, dict[str, Any]]:
    """Carga un archivo `.reactsim` y reconstruye su `SimulationInput`."""
    try:
        raw_payload = json.loads(source.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise CaseFileError(f"No se encontro el archivo de caso: {source}") from exc
    except json.JSONDecodeError as exc:
        raise CaseFileError("El archivo no tiene un formato JSON valido.") from exc

    if not isinstance(raw_payload, dict):
        raise CaseFileError("El archivo de caso no contiene un objeto valido.")
    if raw_payload.get("format") != CASE_FILE_FORMAT:
        raise CaseFileError("El archivo no corresponde al formato ReactSim esperado.")
    if raw_payload.get("version") != CASE_FILE_VERSION:
        raise CaseFileError(
            f"Versión de archivo no soportada: {raw_payload.get('version')!r}."
        )

    metadata = raw_payload.get("metadata", {})
    if not isinstance(metadata, dict):
        metadata = {}

    simulation_input_payload = raw_payload.get("simulation_input")
    if not isinstance(simulation_input_payload, dict):
        raise CaseFileError("El archivo no incluye una definición de caso válida.")

    return _simulation_input_from_dict(simulation_input_payload), metadata


def _simulation_input_to_dict(simulation_input: SimulationInput) -> dict[str, Any]:
    """Convierte el contrato de entrada a un diccionario serializable."""
    return {
        "title": simulation_input.title,
        "volume": _quantity_to_dict(simulation_input.volume),
        "reference_species": simulation_input.reference_species,
        "species": [
            {
                "name": species.name,
                "stoich_coeff": species.stoich_coeff,
                "initial_concentration": _quantity_to_dict(species.initial_concentration),
            }
            for species in simulation_input.species
        ],
        "kinetics": {
            "mode": simulation_input.kinetics.mode,
            "use_arrhenius": simulation_input.kinetics.use_arrhenius,
            "rate_constant": _quantity_to_dict(simulation_input.kinetics.rate_constant),
            "pre_exponential_factor": _quantity_to_dict(
                simulation_input.kinetics.pre_exponential_factor
            ),
            "activation_energy": _quantity_to_dict(
                simulation_input.kinetics.activation_energy
            ),
            "orders": dict(simulation_input.kinetics.orders),
            "custom_expression": simulation_input.kinetics.custom_expression,
        },
        "thermal": {
            "mode": simulation_input.thermal.mode,
            "initial_temperature": _quantity_to_dict(
                simulation_input.thermal.initial_temperature
            ),
            "max_permissible_temperature": _quantity_to_dict(
                simulation_input.thermal.max_permissible_temperature
            ),
            "heat_of_reaction": _quantity_to_dict(
                simulation_input.thermal.heat_of_reaction
            ),
            "density": _quantity_to_dict(simulation_input.thermal.density),
            "heat_capacity": _quantity_to_dict(simulation_input.thermal.heat_capacity),
            "heat_transfer_coefficient": _quantity_to_dict(
                simulation_input.thermal.heat_transfer_coefficient
            ),
            "heat_transfer_area": _quantity_to_dict(
                simulation_input.thermal.heat_transfer_area
            ),
            "jacket_temperature": _quantity_to_dict(
                simulation_input.thermal.jacket_temperature
            ),
        },
        "solver": {
            "strategy": simulation_input.solver.strategy,
            "method": simulation_input.solver.method,
            "t_start": _quantity_to_dict(simulation_input.solver.t_start),
            "t_end": _quantity_to_dict(simulation_input.solver.t_end),
            "output_points": simulation_input.solver.output_points,
            "table_output_rows": simulation_input.solver.table_output_rows,
            "rtol": simulation_input.solver.rtol,
            "atol": simulation_input.solver.atol,
        },
    }


def _simulation_input_from_dict(payload: dict[str, Any]) -> SimulationInput:
    """Reconstruye un `SimulationInput` a partir del contenido de un archivo."""
    try:
        species_payload = payload["species"]
        kinetics_payload = payload["kinetics"]
        thermal_payload = payload["thermal"]
        solver_payload = payload["solver"]
    except KeyError as exc:
        raise CaseFileError(f"Falta el bloque obligatorio {exc.args[0]!r} en el archivo.") from exc

    if not isinstance(species_payload, list):
        raise CaseFileError("El bloque de especies no es valido.")
    if not isinstance(kinetics_payload, dict):
        raise CaseFileError("El bloque de cinética no es valido.")
    if not isinstance(thermal_payload, dict):
        raise CaseFileError("El bloque térmico no es valido.")
    if not isinstance(solver_payload, dict):
        raise CaseFileError("El bloque del solver no es valido.")

    # La reconstrucción se hace por bloques para que los errores de formato
    # se asocien al componente real del archivo y no a un falló genérico.
    species = [
        SpeciesInput(
            name=str(species_item["name"]),
            stoich_coeff=float(species_item["stoich_coeff"]),
            initial_concentration=_quantity_from_dict(species_item["initial_concentration"]),
        )
        for species_item in species_payload
    ]

    kinetics = KineticsInput(
        mode=str(kinetics_payload.get("mode", "power_law")),
        use_arrhenius=bool(kinetics_payload.get("use_arrhenius", False)),
        rate_constant=_quantity_from_dict(kinetics_payload.get("rate_constant")),
        pre_exponential_factor=_quantity_from_dict(
            kinetics_payload.get("pre_exponential_factor")
        ),
        activation_energy=_quantity_from_dict(kinetics_payload.get("activation_energy")),
        orders={
            str(species_name): float(order)
            for species_name, order in dict(kinetics_payload.get("orders", {})).items()
        },
        custom_expression=str(kinetics_payload.get("custom_expression", "")),
    )

    thermal = ThermalInput(
        mode=str(thermal_payload.get("mode", "isothermal")),
        initial_temperature=_quantity_from_dict(thermal_payload["initial_temperature"]),
        max_permissible_temperature=_quantity_from_dict(
            thermal_payload.get("max_permissible_temperature")
        ),
        heat_of_reaction=_quantity_from_dict(thermal_payload.get("heat_of_reaction")),
        density=_quantity_from_dict(thermal_payload.get("density")),
        heat_capacity=_quantity_from_dict(thermal_payload.get("heat_capacity")),
        heat_transfer_coefficient=_quantity_from_dict(
            thermal_payload.get("heat_transfer_coefficient")
        ),
        heat_transfer_area=_quantity_from_dict(thermal_payload.get("heat_transfer_area")),
        jacket_temperature=_quantity_from_dict(thermal_payload.get("jacket_temperature")),
    )

    solver = SolverInput(
        strategy=str(solver_payload.get("strategy", "auto")),
        method=str(solver_payload.get("method", "RK45")),
        t_start=_quantity_from_dict(solver_payload["t_start"]),
        t_end=_quantity_from_dict(solver_payload["t_end"]),
        output_points=int(solver_payload.get("output_points", 250)),
        table_output_rows=int(solver_payload.get("table_output_rows", 20)),
        rtol=float(solver_payload.get("rtol", 1.0e-6)),
        atol=float(solver_payload.get("atol", 1.0e-9)),
    )

    return SimulationInput(
        title=str(payload.get("title", "Caso batch ideal")),
        volume=_quantity_from_dict(payload["volume"]),
        reference_species=None
        if payload.get("reference_species") in ("", None)
        else str(payload.get("reference_species")),
        species=species,
        kinetics=kinetics,
        thermal=thermal,
        solver=solver,
    )


def _quantity_to_dict(quantity: QuantityInput | None) -> dict[str, Any] | None:
    """Serializa una cantidad con valor y unidad o preserva un `None` opcional."""
    if quantity is None:
        return None
    return {
        "value": quantity.value,
        "unit": quantity.unit,
    }


def _quantity_from_dict(payload: dict[str, Any] | None) -> QuantityInput | None:
    """Reconstruye una cantidad a partir de su representación JSON."""
    if payload is None:
        return None
    if not isinstance(payload, dict):
        raise CaseFileError("Se esperaba una cantidad con valor y unidad.")
    try:
        return QuantityInput(value=float(payload["value"]), unit=str(payload["unit"]))
    except KeyError as exc:
        raise CaseFileError(
            f"Cantidad incompleta en el archivo. Falta {exc.args[0]!r}."
        ) from exc
    except (TypeError, ValueError) as exc:
        raise CaseFileError("Una cantidad del archivo tiene un valor no numérico.") from exc
