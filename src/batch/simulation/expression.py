from __future__ import annotations

"""
Compila y evalúa expresiones cinéticas personalizadas de forma segura.

Este módulo valida la sintaxis y las operaciones permitidas antes de compilar
una expresión escrita por el usuario. Su objetivo es habilitar cinéticas
personalizadas sin exponer al simulador a ejecución arbitraria de Python.
"""

import ast
import math
from dataclasses import dataclass

# Solo se exponen funciones matemáticas puras que tienen sentido en una
# expresión escalar de velocidad de reacción.
ALLOWED_FUNCTIONS = {
    "exp": math.exp,
    "log": math.log,
    "log10": math.log10,
    "sqrt": math.sqrt,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "abs": abs,
    "min": min,
    "max": max,
}

# El árbol sintáctico se restringe a operaciones algebraicas simples para que
# la expresión se comporte como una ley cinética y no como código general.
ALLOWED_NODES = (
    ast.Expression,
    ast.BinOp,
    ast.UnaryOp,
    ast.Add,
    ast.Sub,
    ast.Mult,
    ast.Div,
    ast.Pow,
    ast.Mod,
    ast.USub,
    ast.UAdd,
    ast.Load,
    ast.Call,
    ast.Name,
    ast.Constant,
)


class ExpressionError(ValueError):
    """Error específico para sintaxis, símbolos u operaciones no permitidas."""


@dataclass(slots=True)
class CompiledExpression:
    """Expresión cinética ya validada y compilada para evaluación repetida."""

    source: str
    code: object

    def evaluate(self, symbols: dict[str, float]) -> float:
        """Evalúa la expresión en un entorno matemático controlado."""

        namespace = dict(ALLOWED_FUNCTIONS)
        namespace.update(symbols)

        # `eval` se ejecuta sin `__builtins__` para impedir acceso a funciones,
        # imports o atributos ajenos al contrato del simulador.
        value = eval(self.code, {"__builtins__": {}}, namespace)
        return float(value)


def compile_expression(expression: str, allowed_symbols: set[str]) -> CompiledExpression:
    """Valida y compila una expresión cinética segura."""

    source = expression.strip()
    if not source:
        raise ExpressionError("La expresión cinética no puede estar vacía.")

    try:
        tree = ast.parse(source, mode="eval")
    except SyntaxError as exc:
        raise ExpressionError("La expresión cinética no es válida.") from exc

    # Se revisa el árbol completo porque una expresión aparentemente simple
    # puede ocultar llamadas, nombres o nodos no permitidos en profundidad.
    for node in ast.walk(tree):
        if not isinstance(node, ALLOWED_NODES):
            raise ExpressionError("La expresión contiene una construcción no permitida.")

        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name) or node.func.id not in ALLOWED_FUNCTIONS:
                raise ExpressionError("La expresión usa una función no permitida.")
            if node.keywords:
                raise ExpressionError("La expresión no admite argumentos nombrados.")

        if isinstance(node, ast.Name):
            if node.id not in allowed_symbols and node.id not in ALLOWED_FUNCTIONS:
                raise ExpressionError(f"La expresión usa un símbolo no soportado: {node.id}")

    code = compile(tree, "<kinetics-expression>", "eval")
    return CompiledExpression(source=source, code=code)
