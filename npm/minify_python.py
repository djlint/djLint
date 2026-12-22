"""Make Python source smaller without spoiling its tracebacks.

Comments and docstrings go, and so does all but one space per level of the
indentation. The rest stays as written, each line where it was, so a traceback
shows the code and the line numbers of the original source.

npm/build.py and docs/demo_python.py use it. djlint-vscode has the same in
build/minify_python.py, with tests: change both.
"""

from __future__ import annotations

import ast
import importlib.util
import tokenize
from io import StringIO


def _drop_strings(tree: ast.Module, lines: list[str]) -> None:
    """Drop the statements that are only a string, from the tree and the lines.

    One that shares a line with other code stays.
    """
    for node in ast.walk(tree):
        for field in ("body", "orelse", "finalbody"):
            body = getattr(node, field, None)
            # A lambda's body is an expression.
            if not isinstance(body, list) or not body:
                continue
            kept: list[ast.stmt] = []
            for statement in body:
                match statement:
                    case ast.Expr(ast.Constant(str()), lineno=first, end_lineno=int(last)):
                        # The columns of a syntax tree count bytes.
                        before = lines[first - 1].encode()[: statement.col_offset]
                        after = lines[last - 1].encode()[statement.end_col_offset :].lstrip()
                        if not before.strip() and (not after or after.startswith(b"#")):
                            lines[first - 1 : last] = [""] * (last - first + 1)
                            continue
                    case _:
                        pass
                kept.append(statement)
            if not kept:
                # The syntax needs a statement there.
                first = body[0].lineno
                lines[first - 1] = " " * body[0].col_offset + "0"
                zero = ast.Constant(0, lineno=first, end_lineno=first)
                kept.append(ast.Expr(zero, lineno=first, end_lineno=first))
            body[:] = kept


def _drop_layout(lines: list[str]) -> None:
    """Drop the comments and cut the indentation down."""
    indents: dict[int, int] = {}
    level = nested = last = 0
    starts_statement = True
    source = StringIO("\n".join(lines))
    for kind, _, (row, column), (end_row, _), _ in tokenize.generate_tokens(source.readline):
        if kind in {tokenize.INDENT, tokenize.DEDENT}:
            level += 1 if kind == tokenize.INDENT else -1
            continue
        if kind == tokenize.ENDMARKER:
            break
        # An f-string can show its own code, as f"{x = }" does, so it stays as it is.
        name = tokenize.tok_name[kind]
        nested -= name.endswith("STRING_END")
        if not nested:
            if kind == tokenize.COMMENT:
                lines[row - 1] = lines[row - 1][:column].rstrip()
            # A line that begins inside a string isn't the code's to indent.
            # One with only a backslash has no token, and gets the indentation of the next.
            for index in range(last, row):
                indents[index] = level if starts_statement else 0
        nested += name.endswith("STRING_START")
        last = end_row
        if kind not in {tokenize.COMMENT, tokenize.NL}:
            starts_statement = kind == tokenize.NEWLINE
    for index, indent in indents.items():
        code = lines[index].lstrip()
        lines[index] = " " * indent + code if code else ""


def _shape(tree: ast.Module) -> tuple[str, list[tuple[int | None, int | None]]]:
    """Give the code of a module and the lines each piece of it is on."""
    return ast.dump(tree), [
        (getattr(node, "lineno", None), getattr(node, "end_lineno", None))
        for node in ast.walk(tree)
        # A block ends earlier without the string it ended with.
        if not isinstance(getattr(node, "body", None), list)
    ]


def minify(source: bytes) -> bytes:
    text = importlib.util.decode_source(source)
    tree = ast.parse(text)
    lines = text.split("\n")
    # A module that reads its own docstring keeps every string.
    if not any(isinstance(node, ast.Name) and node.id == "__doc__" for node in ast.walk(tree)):
        _drop_strings(tree, lines)
    _drop_layout(lines)
    minified = "\n".join(lines).rstrip("\n")
    if _shape(ast.parse(minified)) != _shape(tree):
        msg = "minifying changed the code or moved its lines"
        raise ValueError(msg)
    return minified.encode()
