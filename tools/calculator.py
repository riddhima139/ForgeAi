"""Simple arithmetic calculator tool."""
from __future__ import annotations
import ast
import operator


_SAFE_OPS = {
    ast.Add: operator.add, ast.Sub: operator.sub,
    ast.Mult: operator.mul, ast.Div: operator.truediv,
    ast.Pow: operator.pow, ast.Mod: operator.mod,
    ast.USub: operator.neg,
}


def _safe_eval(expr: str) -> float:
    tree = ast.parse(expr.strip(), mode="eval")

    def _eval(node):
        if isinstance(node, ast.Expression):
            return _eval(node.body)
        elif isinstance(node, ast.Constant):
            return node.value
        elif isinstance(node, ast.BinOp):
            left, right = _eval(node.left), _eval(node.right)
            return _SAFE_OPS[type(node.op)](left, right)
        elif isinstance(node, ast.UnaryOp):
            return _SAFE_OPS[type(node.op)](_eval(node.operand))
        raise ValueError(f"Unsupported expression node: {type(node)}")

    return _eval(tree)


class CalculatorTool:
    name = "calculator"
    description = "Evaluates a mathematical expression and returns the numeric result."
    parameters = {
        "type": "object",
        "properties": {
            "expression": {
                "type": "string",
                "description": "A safe arithmetic expression, e.g. '(30 - 12) * 1.5'",
            }
        },
        "required": ["expression"],
    }

    def run(self, arguments: dict) -> str:
        expr = arguments.get("expression", "")
        try:
            result = _safe_eval(expr)
            return f"Result: {result}"
        except Exception as e:
            return f"[Calculator error] {e}"

    def openai_schema(self) -> dict:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }
