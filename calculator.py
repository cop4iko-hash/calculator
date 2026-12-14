#!/usr/bin/env python3
"""Простой калькулятор с красивым консольным интерфейсом (urwid).

Запуск в Termux:
    pkg install python python-urwid
    python calculator.py

Управление:
    цифры и знаки — с клавиатуры или кнопками на экране,
    Enter — «=», Backspace — стереть, Esc — сброс, q — выход.
"""

import ast
import math
import operator


# ---------- Безопасное вычисление ----------

def _pow(a, b):
    """Возведение в степень с защитой от слишком больших чисел."""
    if abs(b) > 1000 or abs(a) > 1e100:
        raise ValueError("слишком большое число")
    return a ** b


_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Mod: operator.mod,
    ast.Pow: _pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


def safe_eval(expr):
    """Вычисляет арифметическое выражение.

    Разрешены только числа и операции + - * / % ** ( ), поэтому eval здесь безопасен.
    """
    tree = ast.parse(expr, mode="eval")

    def ev(n):
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.UnaryOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](ev(n.operand))
        raise ValueError("недопустимое выражение")

    result = ev(tree.body)
    if isinstance(result, complex):
        raise ValueError("недопустимое выражение")
    if isinstance(result, float) and not math.isfinite(result):
        raise ValueError("недопустимое выражение")
    return result


def format_result(v):
    """Результат без длинных хвостов вида 0.30000000000000004."""
    if isinstance(v, int) and abs(v) < 10 ** 15:
        return str(v)
    try:
        f = float(v)
    except OverflowError:
        raise ValueError("слишком большое число")
    if f == int(f) and abs(f) < 10 ** 15:
        return str(int(f))
    return f"{f:.10g}"


# ---------- Интерфейс ----------

BUTTONS = [
    ("C", "op"), ("⌫", "op"), ("(", "op"), (")", "op"),
    ("7", "num"), ("8", "num"), ("9", "num"), ("÷", "op"),
    ("4", "num"), ("5", "num"), ("6", "num"), ("×", "op"),
    ("1", "num"), ("2", "num"), ("3", "num"), ("−", "op"),
    ("0", "num"), (".", "num"), ("=", "eq"), ("+", "op"),
]

PALETTE = [
    ("bg", "white", "black"),
    ("title", "black", "dark cyan", "bold"),
    ("box", "dark cyan", "black"),
    ("display", "black", "light gray"),
    ("num", "white", "dark blue"),
    ("numfocus", "black,bold", "light cyan"),
    ("op", "black", "light gray"),
    ("opfocus", "black,bold", "white"),
    ("eq", "black", "yellow", "bold"),
    ("eqfocus", "black,bold", "white"),
    ("hint", "dark cyan", "black"),
]

# Символы, которые можно ввести с клавиатуры
CHAR_KEYS = frozenset("0123456789.+-*/()%^")
# Красивые заменители для знаков с клавиатуры
PRETTY = str.maketrans({"*": "×", "/": "÷", "-": "−"})
MAX_LEN = 64


def build_ui():
    """Собирает интерфейс. Возвращает (виджет, press, on_key)."""
    import urwid

    expr = ""
    just_evaluated = False

    display = urwid.Text("0", align="right", wrap="clip")

    def shown_text():
        if not expr:
            return "0"
        if len(expr) > 24:
            return "…" + expr[-23:]
        return expr

    def refresh():
        display.set_text(shown_text())

    def press(label):
        nonlocal expr, just_evaluated
        if label == "C":
            expr = ""
        elif label == "⌫":
            expr = expr[:-1]
        elif label == "=":
            if not expr:
                return
            try:
                text = (expr.replace("×", "*").replace("÷", "/")
                        .replace("−", "-").replace("^", "**"))
                expr = format_result(safe_eval(text))
            except Exception:
                expr = ""
                display.set_text("Ошибка")
                return
            just_evaluated = True
            refresh()
            return
        else:
            # После «=» новая цифра начинает новый расчёт, а знак продолжает старый
            if just_evaluated and (label.isdigit() or label == "."):
                expr = ""
            if len(expr) >= MAX_LEN:
                return
            expr += label
        just_evaluated = False
        refresh()

    def on_key(key):
        if key in CHAR_KEYS:
            press(key.translate(PRETTY))
        elif key == "backspace":
            press("⌫")
        elif key == "esc":
            press("C")
        elif key in ("q", "Q", "ctrl c"):
            raise urwid.ExitMainLoop()

    cells = []
    for label, style in BUTTONS:
        cb = lambda _btn, l=label: press(l)
        try:
            btn = urwid.Button(label, on_press=cb, left="", right="", align="center")
        except TypeError:  # старые версии urwid
            btn = urwid.Button(label, on_press=cb)
            for name in ("left_caption", "right_caption", "button_left", "button_right"):
                if hasattr(btn, name):
                    setattr(btn, name, "")
            btn.set_label(label)
        cells.append(urwid.AttrMap(btn, style, style + "focus"))
    grid = urwid.GridFlow(cells, 6, 1, 0, "center")

    screen = urwid.AttrMap(
        urwid.Pile([
            urwid.Text(""),
            urwid.Padding(display, left=2, right=2),
            urwid.Text(""),
        ]),
        "display",
    )

    pile = urwid.Pile([screen, urwid.Text(""), grid, urwid.Text("")])
    box = urwid.AttrMap(
        urwid.LineBox(pile, title=" Калькулятор ", title_attr="title"), "box")

    hint = urwid.AttrMap(urwid.Pile([
        urwid.Text("Enter = • Esc сброс • q выход", align="center"),
        urwid.Text("Backspace стирает символ", align="center"),
    ]), "hint")

    class Root(urwid.Frame):
        # Enter всегда означает «=», даже когда фокус на кнопке
        def keypress(self, size, key):
            if key == "enter":
                press("=")
                return None
            return super().keypress(size, key)

    body = urwid.Filler(
        urwid.Padding(box, align="center", width=32),
        valign="middle", height="flow",
    )
    root = urwid.AttrMap(Root(body=body, footer=hint), "bg")
    return root, press, on_key


def main():
    try:
        import urwid
    except ImportError:
        print("Не найдена библиотека urwid. Установите её командой:")
        print("  pkg install python-urwid")
        return 1
    root, _press, on_key = build_ui()
    urwid.MainLoop(root, palette=PALETTE, unhandled_input=on_key).run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
