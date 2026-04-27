from __future__ import annotations

"""
Genera reportes PDF a partir del último caso simulado en ReactSim.

El objetivo de este módulo es transformar el estado actual de la GUI y del
motor numérico en un documento portable que preserve entradas, resumen,
mensajes, trazas y gráficas relevantes del caso.
"""

from datetime import datetime
from pathlib import Path
from textwrap import wrap

from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.figure import Figure

from batch.simulation.models import SimulationCase, SimulationInput, SimulationResult
from batch.ui.theme import APP_TITLE
from batch.ui.window.components import PlotPayload, draw_plot_payload


def export_case_report(
    destination: Path,
    simulation_input: SimulationInput,
    case: SimulationCase,
    result: SimulationResult,
    plot_payloads: list[PlotPayload],
    trace_text: str,
    summary_text: str,
    messages_text: str,
) -> None:
    """Genera un PDF completo del caso actualmente simulado."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    with PdfPages(destination) as pdf:
        _add_cover_page(pdf, simulation_input, case, result, created_at)
        _add_text_pages(pdf, "Resumen del caso", _build_summary_lines(simulation_input, case, result, summary_text))
        _add_text_pages(pdf, "Mensajes y diagnóstico", messages_text.splitlines())
        _add_text_pages(pdf, "Lógica y trazabilidad del cálculo", trace_text.splitlines(), monospace=True)
        for payload in plot_payloads:
            _add_plot_page(pdf, payload)


def _build_summary_lines(
    simulation_input: SimulationInput,
    case: SimulationCase,
    result: SimulationResult,
    summary_text: str,
) -> list[str]:
    """Construye el contenido textual base del reporte exportable."""
    lines: list[str] = []
    lines.append("Entradas originales desde la GUI")
    lines.append("")
    lines.append(f"Título del caso: {simulation_input.title or 'Caso batch ideal'}")
    lines.append(f"Modo térmico solicitado: {simulation_input.thermal.mode}")
    lines.append(
        f"Ventana temporal: {simulation_input.solver.t_start.value} {simulation_input.solver.t_start.unit} "
        f"-> {simulation_input.solver.t_end.value} {simulation_input.solver.t_end.unit}"
    )
    lines.append(f"Volumen: {simulation_input.volume.value} {simulation_input.volume.unit}")
    lines.append(
        f"Estrategia del solver: {simulation_input.solver.strategy} | Método manual: {simulation_input.solver.method}"
    )
    lines.append("")
    lines.append("Especies")
    for species in simulation_input.species:
        lines.append(
            f"- {species.name}: nu = {species.stoich_coeff}, "
            f"C0 = {species.initial_concentration.value} {species.initial_concentration.unit}"
        )
    lines.append("")
    lines.append("Caso normalizado a SI")
    lines.append(f"- Volumen interno: {case.volume:.6g} m^3")
    lines.append(f"- Tiempo interno: {case.solver.t_start:.6g} s -> {case.solver.t_end:.6g} s")
    lines.append(f"- Temperatura inicial interna: {case.thermal.initial_temperature:.6g} K")
    for species in case.species:
        lines.append(f"- {species.name}: C0 interna = {species.initial_concentration:.6g} mol/m^3")
    lines.append("")
    lines.append("Resultados clave")
    lines.append(f"- Método final: {result.solver_method}")
    lines.append(
        f"- Métodos intentados: {result.solver_diagnostics.get('attempted_methods', result.solver_method)}"
    )
    lines.append(f"- Especie de referencia: {result.reference_species}")
    lines.append(f"- Reactivo limitante: {result.limiting_species}")
    lines.append(f"- Conversión final: {result.conversion[-1]:.6f}")
    if result.recommended_stop_time is not None:
        lines.append(f"- Tiempo recomendado de parada: {result.recommended_stop_time:.6g} s")
    if result.temperature is None:
        lines.append(f"- Temperatura final: {case.thermal.initial_temperature:.6g} K")
    else:
        lines.append(f"- Temperatura final: {result.temperature[-1]:.6g} K")
        if result.max_permissible_temperature is not None:
            lines.append(
                f"- Temperatura máxima permisible: {result.max_permissible_temperature:.6g} K"
            )
            lines.append(
                "- Cumplimiento TMP: NO"
                if result.max_temperature_exceeded
                else "- Cumplimiento TMP: SI"
            )
    lines.append("")
    lines.append("Resumen generado por la interfaz")
    lines.extend(summary_text.splitlines())
    return lines


def _add_cover_page(
    pdf: PdfPages,
    simulation_input: SimulationInput,
    case: SimulationCase,
    result: SimulationResult,
    created_at: str,
) -> None:
    """Agrega la portada del reporte con identificación y resultados clave."""
    figure = Figure(figsize=(8.27, 11.69), facecolor="#ffffff")
    axis = figure.add_axes([0, 0, 1, 1])
    axis.set_axis_off()

    axis.text(0.08, 0.92, APP_TITLE, fontsize=20, fontweight="bold", family="DejaVu Sans")
    axis.text(0.08, 0.88, "Reporte de caso simulado", fontsize=12, family="DejaVu Sans", color="#486581")
    axis.text(0.08, 0.83, f"Caso: {simulation_input.title or 'Caso batch ideal'}", fontsize=14, family="DejaVu Sans")
    axis.text(0.08, 0.79, f"Fecha de exportación: {created_at}", fontsize=10, family="DejaVu Sans", color="#52606d")

    blocks = [
        ("Configuración", [
            f"Modo térmico: {case.thermal.mode}",
            f"Volumen interno: {case.volume:.6g} m^3",
            f"Tiempo final interno: {case.solver.t_end:.6g} s",
            f"Estrategia del solver: {case.solver.strategy}",
        ]),
        ("Resultados", [
            f"Método final: {result.solver_method}",
            f"Conversión final: {result.conversion[-1]:.6f}",
            f"Especie de referencia: {result.reference_species}",
            f"Reactivo limitante: {result.limiting_species}",
        ]),
        ("Alcance actual", [
            "Reactor batch ideal homogéneo, liquido, mezcla perfecta.",
            "Volumen constante y una sola reacción irreversible.",
            "El reporte adjunta gráficas, resumen y terminal de calculo.",
        ]),
    ]

    y = 0.70
    for title, lines in blocks:
        axis.text(0.08, y, title, fontsize=12, fontweight="bold", family="DejaVu Sans")
        y -= 0.03
        for line in lines:
            axis.text(0.10, y, line, fontsize=10, family="DejaVu Sans")
            y -= 0.028
        y -= 0.03

    pdf.savefig(figure)


def _add_text_pages(
    pdf: PdfPages,
    title: str,
    lines: list[str],
    monospace: bool = False,
) -> None:
    """Distribuye bloques de texto en una o varias páginas del PDF."""
    family = "DejaVu Sans Mono" if monospace else "DejaVu Sans"
    page_number = 1
    figure, axis, y = _new_text_page(title, page_number)

    for raw_line in lines:
        stripped = raw_line.rstrip()
        if not stripped:
            y -= 0.018
            if y < 0.08:
                pdf.savefig(figure)
                page_number += 1
                figure, axis, y = _new_text_page(title, page_number)
            continue

        indent = 0.09
        width = 94
        fontweight = "normal"
        if stripped.startswith("- "):
            indent = 0.11
            width = 88
        elif stripped.endswith(":") or stripped.startswith("["):
            fontweight = "bold"

        # El texto se envuelve manualmente para mantener una maquetación
        # estable y predecible, independiente del backend del PDF.
        wrapped = wrap(stripped, width=width) or [stripped]
        for line in wrapped:
            if y < 0.08:
                pdf.savefig(figure)
                page_number += 1
                figure, axis, y = _new_text_page(title, page_number)
            axis.text(
                indent,
                y,
                line,
                fontsize=9.6 if not monospace else 8.8,
                family=family,
                fontweight=fontweight,
                va="top",
                ha="left",
                color="#102a43",
            )
            y -= 0.018 if not monospace else 0.017

    pdf.savefig(figure)


def _new_text_page(title: str, page_number: int) -> tuple[Figure, object, float]:
    """Crea una nueva página de texto con cabecera y numeración básica."""
    figure = Figure(figsize=(8.27, 11.69), facecolor="#ffffff")
    axis = figure.add_axes([0, 0, 1, 1])
    axis.set_axis_off()
    axis.text(0.08, 0.95, title, fontsize=15, fontweight="bold", family="DejaVu Sans")
    axis.text(
        0.92,
        0.03,
        f"Pag. {page_number}",
        fontsize=9,
        family="DejaVu Sans",
        ha="right",
        color="#6b7280",
    )
    return figure, axis, 0.91


def _add_plot_page(pdf: PdfPages, payload: PlotPayload) -> None:
    """Agrega una página dedicada a una gráfica del caso simulado."""
    figure = Figure(figsize=(11.0, 7.4), facecolor="#ffffff", tight_layout=True)
    axis = figure.add_subplot(111)
    axis.set_title(payload.title, fontsize=14, color="#102a43")
    draw_plot_payload(axis, payload, progress=1.0)

    if payload.note:
        figure.text(0.07, 0.02, payload.note, fontsize=9, family="DejaVu Sans", color="#486581")

    pdf.savefig(figure)
