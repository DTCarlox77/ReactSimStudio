# `ui`.

Este módulo contiene la capa visual de ReactSim.

## Responsabilidades.

- Arrancar la aplicación.
- Aplicar el tema visual global.
- Mostrar la pantalla de inicio.
- Crear la ventana principal y conectar sus acciones con el motor de simulación.

## Archivos principales.

- `main.py` es el punto de entrada gráfico.
- `theme.py` define la paleta, el estilo y las rutas visuales compartidas.
- `splash.py` muestra la pantalla de carga previa a la ventana principal.
- `main_window.py` actúa como fachada ligera para importar `MainWindow`.
- `window/` divide la ventana principal en piezas pequeñas y mantenibles.

## Criterio de diseño.

La interfaz no implementa física ni lógica de integración. Su trabajo es capturar entradas, invocar el motor y presentar resultados de forma clara.
