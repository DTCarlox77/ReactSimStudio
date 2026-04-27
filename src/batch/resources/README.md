# `resources`.

Este módulo agrupa los archivos estáticos que ReactSim necesita en tiempo de ejecución.

## Contenido.

- `benchmarks/` contiene casos `.reactsim` listos para cargar desde la interfaz.
- `icons/` almacena el ícono principal, los íconos auxiliares y el SVG del splash.
- `__init__.py` resuelve rutas tanto en modo desarrollo como en versión empaquetada.

## Importancia en distribución.

Cuando ReactSim se compila con PyInstaller, este módulo permite seguir encontrando los benchmarks, los íconos y la documentación sin depender de rutas relativas frágiles.
