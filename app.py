"""Scientific calculator backend: Flask + SQLite.

Endpoints:
  POST   /api/calculate       {expression, angle_mode}  -> evaluates and saves to history
  GET    /api/history         -> latest calculations
  DELETE /api/history/<id>    -> delete one entry
  DELETE /api/history         -> clear all
"""
import ast
import math
import operator
import os
import sqlite3
from datetime import datetime, timezone

from flask import Flask, g, jsonify, request, send_from_directory

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("CALC_DB", os.path.join(BASE_DIR, "calculator.db"))

app = Flask(__name__, static_folder="static", static_url_path="/static")


# ---------------------------------------------------------------- database
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    with sqlite3.connect(DB_PATH) as db:
        db.execute(
            """CREATE TABLE IF NOT EXISTS history (
                   id INTEGER PRIMARY KEY AUTOINCREMENT,
                   expression TEXT NOT NULL,
                   result TEXT NOT NULL,
                   angle_mode TEXT NOT NULL,
                   created_at TEXT NOT NULL
               )"""
        )


# --------------------------------------------------------- safe evaluator
class CalcError(Exception):
    pass


MAX_EXPR_LEN = 300
MAX_POWER = 10000


def _factorial(n):
    if abs(n - round(n)) > 1e-12 or n < 0:
        raise CalcError("Factorial needs a non-negative integer")
    n = int(round(n))
    if n > 170:
        raise CalcError("Factorial too large")
    return math.factorial(n)


def _power(a, b):
    if abs(b) > MAX_POWER:
        raise CalcError("Exponent too large")
    try:
        r = a ** b
    except ZeroDivisionError:
        raise CalcError("Division by zero")
    if isinstance(r, complex):
        raise CalcError("Result is not a real number")
    return r


BIN_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Mod: operator.mod,
    ast.Pow: _power,
}
UNARY_OPS = {ast.UAdd: operator.pos, ast.USub: operator.neg}

CONSTANTS = {"pi": math.pi, "e": math.e, "tau": math.tau}


def build_functions(angle_mode):
    to_rad = (lambda x: math.radians(x)) if angle_mode == "deg" else (lambda x: x)
    from_rad = (lambda x: math.degrees(x)) if angle_mode == "deg" else (lambda x: x)

    def tan(x):
        r = to_rad(x)
        if abs(math.cos(r)) < 1e-15:
            raise CalcError("tan is undefined here")
        return math.tan(r)

    return {
        "sin": lambda x: math.sin(to_rad(x)),
        "cos": lambda x: math.cos(to_rad(x)),
        "tan": tan,
        "asin": lambda x: from_rad(math.asin(x)),
        "acos": lambda x: from_rad(math.acos(x)),
        "atan": lambda x: from_rad(math.atan(x)),
        "sinh": math.sinh,
        "cosh": math.cosh,
        "tanh": math.tanh,
        "log": math.log10,
        "ln": math.log,
        "sqrt": math.sqrt,
        "cbrt": lambda x: math.copysign(abs(x) ** (1 / 3), x),
        "abs": abs,
        "exp": math.exp,
        "fact": _factorial,
        "floor": math.floor,
        "ceil": math.ceil,
    }


def evaluate(expression, angle_mode="deg"):
    if len(expression) > MAX_EXPR_LEN:
        raise CalcError("Expression too long")
    expr = expression.strip()
    if not expr:
        raise CalcError("Empty expression")

    # Friendly symbols -> Python syntax
    expr = (
        expr.replace("^", "**")
        .replace("×", "*")
        .replace("÷", "/")
        .replace("−", "-")
        .replace("π", "pi")
        .replace("√", "sqrt")
    )
    # Postfix factorial: 5! or (2+3)!  -> fact(5) / fact((2+3))
    import re
    while "!" in expr:
        m = re.search(r"(\d+(?:\.\d+)?|\([^()]*\))!", expr)
        if not m:
            raise CalcError("Invalid use of '!'")
        expr = expr[: m.start()] + f"fact({m.group(1)})" + expr[m.end():]

    functions = build_functions(angle_mode)

    try:
        tree = ast.parse(expr, mode="eval")
    except SyntaxError:
        raise CalcError("Syntax error")

    def ev(node):
        if isinstance(node, ast.Expression):
            return ev(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) \
                and not isinstance(node.value, bool):
            return node.value
        if isinstance(node, ast.Name):
            if node.id in CONSTANTS:
                return CONSTANTS[node.id]
            raise CalcError(f"Unknown name '{node.id}'")
        if isinstance(node, ast.BinOp) and type(node.op) in BIN_OPS:
            return BIN_OPS[type(node.op)](ev(node.left), ev(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in UNARY_OPS:
            return UNARY_OPS[type(node.op)](ev(node.operand))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
                and node.func.id in functions and len(node.args) == 1 \
                and not node.keywords:
            return functions[node.func.id](ev(node.args[0]))
        raise CalcError("Unsupported expression")

    try:
        value = ev(tree)
    except CalcError:
        raise
    except ZeroDivisionError:
        raise CalcError("Division by zero")
    except (ValueError, OverflowError):
        raise CalcError("Math error")

    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            raise CalcError("Math error")
        value = float(f"{value:.12g}")  # hide float noise like 0.30000000000000004
        if value == int(value) and abs(value) < 1e15:
            value = int(value)
    return value


def fmt(value):
    if isinstance(value, float):
        return f"{value:.12g}"
    if isinstance(value, int) and abs(value) >= 10 ** 15:
        return f"{float(value):.12g}"
    return str(value)


# --------------------------------------------------------------- routes
@app.route("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.post("/api/calculate")
def calculate():
    data = request.get_json(silent=True) or {}
    expression = str(data.get("expression", ""))
    angle_mode = data.get("angle_mode", "deg")
    if angle_mode not in ("deg", "rad"):
        angle_mode = "deg"
    try:
        result = fmt(evaluate(expression, angle_mode))
    except CalcError as err:
        return jsonify({"error": str(err)}), 400
    except OverflowError:
        return jsonify({"error": "Number too large"}), 400

    db = get_db()
    cur = db.execute(
        "INSERT INTO history (expression, result, angle_mode, created_at) VALUES (?,?,?,?)",
        (expression.strip(), result, angle_mode, datetime.now(timezone.utc).isoformat()),
    )
    db.commit()
    return jsonify({"id": cur.lastrowid, "expression": expression.strip(),
                    "result": result, "angle_mode": angle_mode})


@app.get("/api/history")
def history():
    limit = min(max(request.args.get("limit", 50, type=int), 1), 200)
    rows = get_db().execute(
        "SELECT id, expression, result, angle_mode, created_at FROM history "
        "ORDER BY id DESC LIMIT ?", (limit,)
    ).fetchall()
    return jsonify([dict(r) for r in rows])


@app.delete("/api/history/<int:item_id>")
def delete_item(item_id):
    db = get_db()
    db.execute("DELETE FROM history WHERE id = ?", (item_id,))
    db.commit()
    return jsonify({"ok": True})


@app.delete("/api/history")
def clear_history():
    db = get_db()
    db.execute("DELETE FROM history")
    db.commit()
    return jsonify({"ok": True})


init_db()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5000)), debug=True)
