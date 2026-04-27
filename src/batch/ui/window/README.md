# `ui/window`.

Este submódulo divide la ventana principal en responsabilidades pequeñas para evitar que `MainWindow` crezca de forma inmanejable.

## Archivos principales.

- `core.py` contiene la clase `MainWindow`, el menú y acciones globales.
- `layout.py` construye la interfaz visual y organiza pestañas, paneles y tarjetas.
- `fields.py` centraliza el registro de widgets, tooltips y estados de validación.
- `state.py` maneja reinicios, carga y guardado de casos, y sincronización entre controles.
- `simulation.py` arma las entradas, ejecuta la simulación y vuelca resultados a la GUI.
- `components.py` define piezas reutilizables, como tarjetas métricas y gráficas.
- `dialogs.py` contiene la vista ampliada de gráficas.
- `reporting.py` genera los reportes exportables.
- `tracing.py` construye la traza textual que se muestra en consola.

## Idea clave.

Si se necesita añadir una función nueva, primero conviene decidir si pertenece a construcción de interfaz, manejo de estado o ejecución de simulación, y editar solo ese archivo.
