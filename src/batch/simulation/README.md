# `simulation`.

Este módulo concentra la parte fisicomatemática del simulador.

## Responsabilidades.

- Convertir entradas de usuario a unidades del Sistema Internacional.
- Validar coherencia física y numérica antes de integrar.
- Construir la velocidad de reacción a partir de ley de potencia o expresión personalizada.
- Resolver balances de materia y energía con `scipy.integrate.solve_ivp`.
- Entregar resultados listos para la interfaz y la exportación.

## Archivos principales.

- `models.py` define las estructuras de datos del simulador.
- `units.py` centraliza las conversiones de unidades.
- `validation.py` transforma `SimulationInput` en `SimulationCase` y acumula errores.
- `expression.py` valida y compila expresiones cinéticas seguras.
- `engine.py` integra el sistema y genera perfiles de salida.
- `case_files.py` guarda y recupera casos en formato `.reactsim`.

## Flujo interno.

1. La GUI crea un `SimulationInput`.
2. `normalize_case()` valida, convierte y devuelve un `SimulationCase`.
3. `simulate_case()` construye la cinética, resuelve el sistema y calcula perfiles derivados.
4. El resultado se entrega como `SimulationResult`.

## Nota de mantenimiento.

Si se agrega una nueva hipótesis de modelado, primero conviene extender `models.py` y `validation.py`, y después ajustar `engine.py`.
