# `batch`.

Este paquete contiene el núcleo de ReactSim.

## Estructura general.

- `simulation/` reúne el modelo matemático, la validación, las conversiones de unidades y el motor numérico.
- `ui/` contiene la interfaz gráfica en PySide6, el tema visual y la pantalla de inicio.
- `resources/` agrupa íconos, benchmarks y archivos auxiliares que también deben sobrevivir al empaquetado.

## Flujo principal.

1. La interfaz arma un `SimulationInput` con los datos ingresados por el usuario.
2. `simulation/validation.py` convierte esas entradas a SI y crea un `SimulationCase`.
3. `simulation/engine.py` resuelve el problema con `solve_ivp`.
4. La interfaz presenta resultados, gráficas, trazas y exportaciones.

## Intención del diseño.

La separación entre `ui` y `simulation` busca que el motor pueda validarse, probarse y ampliarse sin depender de la GUI.
