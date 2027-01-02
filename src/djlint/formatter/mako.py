"""Keep Mako's line-based syntax out of the formatter's hands.

Mako reads a line that starts with "%" as a control line, as in
`% if x:` and `% endif`, and one that starts with "##" as a comment. Both
must start a line of their own: joined onto another line, a control line
is text and a comment comments out what follows it. The formatter moves
lines around freely, so under the mako profile each of them is swapped
for a marker it keeps in place, and put back as written afterwards.

A `${}` expression is python code, which the formatter would read as
markup, so it is swapped for a marker as well. Chameleon writes its
expressions the same way, and nothing else of Mako's.
"""

from __future__ import annotations

from bisect import bisect_right
from collections import defaultdict, deque
from typing import TYPE_CHECKING, final

import regex as re

from djlint.formatter.tokenizer import tokenize_tags
from djlint.helpers import RE_FLAGS_IMS, RE_FLAGS_MX
from djlint.patterns import compile_pattern

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Final

# A control line or a comment. "%%" writes a literal "%", "%>" ends a python
# block, and a "%}" at the start of a line ends a template tag of another
# language under the all profile.
_MAKO_LINE_PATTERN: Final = compile_pattern(r"^[ \t]*(?:%(?![%>}])|\#\#)[^\n]*", RE_FLAGS_MX)
# What the formatter must leave as written: a `## djlint:off` region, a doc
# or text block, whose contents are a comment and literal output, and a
# python block, whose code is not markup.
_VERBATIM_PATTERN: Final = compile_pattern(
    r"""
      ^[ \t]*\#\#[ \t]*djlint:off\b.*?(?:^[ \t]*\#\#[ \t]*djlint:on\b[^\n]*|\Z)
    | <%(doc|text)\b.*?</%\1>
    | (<%(?![\w/]).*?%>)
    """,
    RE_FLAGS_IMS | re.X,
)
_MARKER_PREFIX: Final = "__djlint_mako_"
# A control line's part in a block: `% else:` and the like go on with one,
# `% endif` and the like end one, and any other line ending in a colon, as
# `% if x:` or `% for a in b:`, starts one.
_BRANCH_PATTERN: Final = compile_pattern(r"%[ \t]*(?:elif|else|except|finally)\b")
_END_PATTERN: Final = compile_pattern(r"%[ \t]*end\w*")
_START_PATTERN: Final = compile_pattern(r"%[ \t]*\w.*:[ \t]*(?:\#.*)?$")
# A Mako tag with a name, as `<%block name="x">` or `<%self:widget>`, and
# its closing tag. A python block has no name.
_MAKO_TAG_PATTERN: Final = compile_pattern(
    r"""<(/?)%([A-Za-z_][\w.:-]*)\b(?:"[^"]*"|'[^']*'|[^'">])*?(/?)>"""
)
# What in a script the template engine reads before the browser sees it.
_SCRIPT_SYNTAX: Final = {
    "mako": ("${", "<%", "</%"),
    "chameleon": ("${", "<?python", "<tal:", "<metal:"),
}
# What Mako's lexer reads in an expression to find the brace that ends it:
# a comment, a string, which may hold a brace, and a bracket.
_STRING_OR_BRACKET: Final = r"""
      "{3}(?:[^\\]|\\.)*?"{3} | '{3}(?:[^\\]|\\.)*?'{3}
    | "(?:[^\\"]++|\\.)*+" | '(?:[^\\']++|\\.)*+'
    | [{}()\[\]]
"""
_EXPRESSION_TOKEN_PATTERN: Final = compile_pattern(
    rf"\#[^\n]*\n | {_STRING_OR_BRACKET}", re.S | re.X
)
# An expression of Chameleon that is text, as in `${string:{a} ${b}}`, which may come after
# a type that takes one. After others, as in `${a | string:b}`, it is a token.
_TEXT_TYPE: Final = r"\s*+(?:[\w-]++:\s*+)*?string:"
_TEXT_EXPRESSION_PATTERN: Final = compile_pattern(rf"\$\{{{_TEXT_TYPE}")
# What to read in one of Chameleon's. It is put on one line first, so a comment goes on to
# its end.
_CHAMELEON_TOKEN_PATTERN: Final = compile_pattern(
    rf"(?P<rest>\# | \|{_TEXT_TYPE}) | {_STRING_OR_BRACKET}", re.S | re.X
)
# Which of the three nesting levels a bracket changes, and by how much.
_BRACKETS: Final = {"{": (0, 1), "}": (0, -1), "(": (1, 1), ")": (1, -1), "[": (2, 1), "]": (2, -1)}
# What a shift of an expression's lines would change: a string or a line
# continuation that runs over lines.
_SPANS_LINES_PATTERN: Final = compile_pattern(r"""'{3}|"{3}|\\\n""")
# What Chameleon reads whole before it looks for expressions in it. The text between
# goes up to the next "<", whatever that "<" is in.
_MARKUP_PATTERN: Final = compile_pattern(
    r"""
      <!--.*?(?:-->|\Z)
    | <!\[CDATA\[.*?(?:\]\]>|\Z)
    | <\?.*?(?:\?>|\Z)
    | (?P<tag><[A-Za-z_:@](?:"[^"]*+"|'[^']*+'|[^"'<>])*+>)
    | <
    """,
    re.S | re.X,
)
_ATTRIBUTE_VALUE_PATTERN: Final = compile_pattern(r"""=\s*+\K(?:"[^"]*+"|'[^']*+')""")
# The digits of an identity, more of them than a template has expressions, so that
# one is enough for `${x}`: the ascii ones, then ideographs from U+4E00 on.
_ASCII_DIGITS: Final = "0123456789abcdefghijklmnopqrstuvwxyz"
_IDENTITY_BASE: Final = 20_000
_FIRST_IDEOGRAPH: Final = 0x4E00
# An expression's stand-in: its identity and underscores, over lines the
# formatter may have joined.
_EXPRESSION_STAND_IN_PATTERN: Final = compile_pattern(
    r"""\$\{[\s"']*([0-9a-z\u4e00-\u9bfb]+)[_\s"']*?\}"""
)
_UNDERSCORES_PATTERN: Final = compile_pattern(r"_+")
_NOT_NEWLINE_PATTERN: Final = compile_pattern(r"[^\n]")
_NOT_QUOTE_PATTERN: Final = compile_pattern(r"""[^"']""")
# Chameleon decodes an expression before it reads it.
_QUOTE_REFERENCE_PATTERN: Final = compile_pattern(
    r"&(?:(quot|\#0*+34|\#x0*+22)|apos|\#0*+39|\#x0*+27);", re.I | re.X
)


@final
class MaskedMako:
    """A piece of the template swapped for a marker.

    The kind says what the piece is: "expression", "attributes", "line",
    "verbatim", or "open" or "close" for a Mako tag. The indent is that of
    the line an expression starts on, or None for one whose lines must not
    move, as in a python block.
    """

    __slots__ = ("indent", "kind", "marker", "text")

    def __init__(self, marker: str, text: str, kind: str, indent: str | None = "") -> None:
        self.marker = marker
        self.text = text
        self.kind = kind
        self.indent = indent


def _blank(html: str, stretches: list[tuple[int, int]]) -> str:
    """Blank stretches of the template to the same length, keeping the newlines."""
    output: list[str] = []
    previous_end = 0
    for start, end in sorted(stretches):
        if start < previous_end:
            continue
        output.extend((html[previous_end:start], _NOT_NEWLINE_PATTERN.sub(" ", html[start:end])))
        previous_end = end
    output.append(html[previous_end:])
    return "".join(output)


def _covers(spans: list[tuple[int, int]]) -> Callable[[int, int], bool]:
    """Whether the spans hold the whole of a stretch of the template."""
    merged: list[list[int]] = []
    for start, end in sorted(spans):
        if merged and start < merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    starts = [start for start, _ in merged]

    def covered(start: int, end: int) -> bool:
        index = bisect_right(starts, start) - 1
        return index >= 0 and end <= merged[index][1]

    return covered


def _expression_end(html: str, start: int, stop: int) -> int:
    """Where the expression that opens at start ends before stop, or -1.

    As in Mako, the expression ends at the first "}" outside a string or a
    comment where no bracket of any kind is open.
    """
    levels = [0, 0, 0]
    for token in _EXPRESSION_TOKEN_PATTERN.finditer(html, start + 2, stop):
        bracket = _BRACKETS.get(token.group())
        if bracket is None:
            continue
        if token.group() == "}" and max(levels) <= 0:
            return token.end()
        levels[bracket[0]] += bracket[1]
    return -1


def _expressions(
    html: str, covered: Callable[[int, int], bool], python_blocks: list[tuple[int, int]]
) -> list[tuple[int, int, bool]]:
    """The `${}` expressions outside the stretches covered.

    Each comes with whether it is in a python block. There it is only text
    in the code, which the formatter leaves alone, but text that reads as a
    stand-in would be taken for one. So it is masked too if it ends inside
    the block. One that holds nothing is a syntax error and left alone.

    Outside a python block, one that never ends is a syntax error in Mako,
    and the search stops there rather than read the rest of the template
    again for each one after it.
    """
    found: list[tuple[int, int, bool]] = []
    block_starts = [block_start for block_start, _ in python_blocks]
    start = html.find("${")
    while start >= 0:
        if covered(start, start + 2):
            start = html.find("${", start + 2)
            continue
        index = bisect_right(block_starts, start) - 1
        block_end = python_blocks[index][1] if index >= 0 else -1
        in_block = start < block_end
        end = _expression_end(html, start, block_end if in_block else len(html))
        if end < 0 and not in_block:
            break
        if end < 0 or not html[start + 2 : end - 1].strip():
            start = html.find("${", start + 2)
            continue
        found.append((start, end, in_block))
        start = html.find("${", end)
    return found


def _alone_on_its_line(html: str, start: int, end: int) -> bool:
    line_start = html.rfind("\n", 0, start) + 1
    line_end = html.find("\n", end)
    return (
        not html[line_start:start].strip()
        and not html[end : None if line_end < 0 else line_end].strip()
    )


def _line_indent(html: str, position: int) -> str:
    """The indentation of the line a position is on."""
    line_start = html.rfind("\n", 0, position) + 1
    line = html[line_start:position]
    return line[: len(line) - len(line.lstrip(" \t"))]


def _block_tags(html: str, covered: Callable[[int, int], bool]) -> list[tuple[int, int, str]]:
    """The Mako tags that hold a block of lines, as `<%block>` or `<%def>`.

    Only a pair whose opening and closing tags each stand alone on their
    line is one: laid out over lines, the tags of `<%block name="title">Hi
    </%block>` would add the line breaks to what the block renders.
    """
    found: list[tuple[int, int, str]] = []
    opened: list[tuple[str, int, int]] = []
    for tag in _MAKO_TAG_PATTERN.finditer(html):
        closing, name, self_closing = tag.group(1, 2, 3)
        start, end = tag.span()
        if self_closing or name in {"doc", "text"} or covered(start, end):
            continue
        if not closing:
            opened.append((name, start, end))
            continue
        for index in range(len(opened) - 1, -1, -1):
            if opened[index][0] == name:
                _, open_start, open_end = opened[index]
                del opened[index:]
                if _alone_on_its_line(html, open_start, open_end) and _alone_on_its_line(
                    html, start, end
                ):
                    found.extend(((open_start, open_end, "open"), (start, end, "close")))
                break
    return found


def _identity(index: int) -> str:
    digits = ""
    while True:
        index, digit = divmod(index, _IDENTITY_BASE)
        digits = (
            _ASCII_DIGITS[digit]
            if digit < len(_ASCII_DIGITS)
            else chr(_FIRST_IDEOGRAPH + digit - len(_ASCII_DIGITS))
        ) + digits
        if not index:
            return digits


def _expression_stand_in(text: str, index: int, *, keep_quotes: bool) -> tuple[str, str]:
    """A stand-in in the shape of the expression, and the identity it holds.

    Each line keeps its indentation and length, so the formatter lays the
    lines out as it would have, and holds no space where the formatter
    could break it or read an attribute. The first run of the expression
    holds its index, or the last digits of it where the run is shorter,
    and underscores fill the rest: a marker would make a short expression
    longer. The stand-ins go back in the order they come in, the identity
    telling apart ones the formatter swapped, as in sorting attributes.

    Chameleon reads an attribute value up to its quote, whatever the quote is
    in, so the stand-in keeps the quotes: `id='${"a"}'` has to stay as it is.
    """
    lines: list[str] = []
    for line in text.split("\n"):
        content = line.lstrip(" \t")
        hidden = _NOT_QUOTE_PATTERN.sub("_", content) if keep_quotes else "_" * len(content)
        lines.append(line[: len(line) - len(content)] + hidden)
    shape = "${" + "\n".join(lines)[2:-1] + "}"
    run = _UNDERSCORES_PATTERN.search(shape, 2)
    if run is None:
        return shape, ""
    identity = _identity(index)[-len(run.group()) :]
    return shape[: run.start()] + identity + shape[run.start() + len(identity) :], identity


def _stand_in(kind: str, text: str, marker: str) -> str:
    """What stands in for the masked text while the formatter runs.

    A control line or Mako tag that starts, goes on with or ends a block
    stands in as a template tag of that part, so the formatter indents the
    lines between as it does any template block. Attributes stand in as one
    attribute, an expression as one of underscores, and anything else as
    a comment, which the formatter keeps on the line it is written on.
    """
    if kind == "attributes":
        return f" {marker}"
    if kind == "open":
        return f"{{% if {marker} %}}"
    if kind == "close":
        return f"{{% endif {marker} %}}"
    if kind == "verbatim":
        return f"<!--{marker}-->"
    if _BRANCH_PATTERN.match(text):
        return f"{{% else {marker} %}}"
    if _END_PATTERN.match(text):
        return f"{{% endif {marker} %}}"
    if _START_PATTERN.match(text):
        return f"{{% if {marker} %}}"
    return f"<!--{marker}-->"


def mask_mako(html: str, *, expressions: bool) -> tuple[str, list[MaskedMako]]:
    """Swap the Mako syntax the formatter must not touch for markers.

    An opening tag that holds a control line, as in an attribute written
    only `% if` some condition holds, keeps its attributes as written: the
    lines between the control lines belong to them. The tag is read with
    the control lines and expressions blanked, so a ">" in a condition, as
    in `% if a > b:`, does not end it.

    Expressions are masked only when asked for: under the all profile a
    `${}` is as likely a javascript template literal.
    """
    if "%" not in html and "##" not in html and not (expressions and "${" in html):
        return html, []

    prefix = _MARKER_PREFIX
    while prefix in html:
        prefix = f"_{prefix}"

    spans: list[tuple[int, int, str]] = []
    python_blocks: list[tuple[int, int]] = []
    for block in _VERBATIM_PATTERN.finditer(html):
        if block.group(2) is not None:
            python_blocks.append(block.span())
        else:
            start, end = block.span()
            start += len(block.group()) - len(block.group().lstrip(" \t"))
            spans.append((start, end, "verbatim"))
    protected = [*python_blocks, *((start, end) for start, end, _ in spans)]
    covered = _covers(protected)

    lines: list[tuple[int, int]] = []
    for line in _MAKO_LINE_PATTERN.finditer(html):
        start, end = line.span()
        start += len(line.group()) - len(line.group().lstrip(" \t"))
        if not covered(start, end):
            lines.append((start, end))
    spans.extend((start, end, "line") for start, end in lines)

    found = (
        _expressions(html, _covers([(start, end) for start, end, _ in spans]), python_blocks)
        if expressions
        else []
    )
    in_python_blocks = {start for start, _, in_block in found if in_block}
    spans.extend((start, end, "expression") for start, end, _ in found)
    covered = _covers([*protected, *((start, end) for start, end, _ in found)])

    blanked = _blank(
        html,
        [
            *(line.span() for line in _MAKO_LINE_PATTERN.finditer(html)),
            *((start, end) for start, end, _ in found),
        ],
    )
    for token in tokenize_tags(blanked):
        if token.closing or token.declaration:
            continue
        # The attributes run up to the ">", or the "/" of "/>", whitespace
        # before it included, so the last control line keeps its line.
        area_end = token.end - (2 if token.self_closing else 1)
        area = html[token.name_end : area_end]
        if "\n" in area and _MAKO_LINE_PATTERN.search(area) and not covered(token.start, token.end):
            spans.append((token.name_end, area_end, "attributes"))

    spans.extend(_block_tags(html, covered))

    swapped = _swap(html, spans, in_python_blocks, prefix, keep_quotes=False)
    return mask_mako(html, expressions=False) if swapped is None else swapped


def _stretches(html: str) -> tuple[list[int], set[int]]:
    """Where each text, comment and attribute value starts and ends, and each python block ends.

    Chameleon looks for the end of an expression only in the one it starts in.
    """
    edges: list[int] = []
    python_ends: set[int] = set()
    for markup in _MARKUP_PATTERN.finditer(html):
        start, end = markup.span()
        edges.append(start)
        if markup.group("tag") is not None:
            for value in _ATTRIBUTE_VALUE_PATTERN.finditer(html, start, end):
                edges.extend(value.span())
        edges.append(end)
        if html.startswith("<?python", start):
            python_ends.add(end)
    return edges, python_ends


def _chameleon_expression_end(html: str, start: int, stop: int) -> int:
    """Where the expression that opens at start ends, or -1. The last "}" it can have is at stop.

    Chameleon takes the longest one it can read, and text and a comment go on to any "}".
    Python ends at the first "}" outside a string where no bracket is open. A "${" there
    opens another one, so this one has no end.
    """
    if _TEXT_EXPRESSION_PATTERN.match(html, start):
        return stop
    levels = [0, 0, 0]
    for token in _CHAMELEON_TOKEN_PATTERN.finditer(html, start + 2, stop):
        text = token.group()
        if token.group("rest") is not None:
            if max(levels) <= 0:
                return stop
            if text == "#":
                return -1
            continue
        bracket = _BRACKETS.get(text)
        if bracket is not None:
            if text == "}" and max(levels) <= 0:
                return token.end()
            if html.startswith("${", token.start() - 1):
                return -1
            levels[bracket[0]] += bracket[1]
    return -1


def _is_escaped(html: str, start: int) -> bool:
    """Whether a "${" is text, as the "$" before it makes it in Chameleon."""
    dollars = start
    while dollars and html[dollars - 1] == "$":
        dollars -= 1
    return (start - dollars) % 2 == 1


def _decoded_quote(match: re.Match[str]) -> str:
    """The quote of a character reference, in as many characters."""
    return ("'" if match.group(1) is None else '"').ljust(len(match.group()))


def chameleon_expressions(html: str) -> list[tuple[int, int, bool]]:
    """The `${}` expressions of a Chameleon template, and if their lines must not move.

    They must not in a python block, in an expression that is text, and in text that reads
    like an expression, as `$${}` does. One that holds nothing or never ends is text as well,
    and left out.
    """
    start = html.find("${")
    if start < 0:
        return []
    found: list[tuple[int, int, bool]] = []
    edges, python_ends = _stretches(html)
    decoded = _QUOTE_REFERENCE_PATTERN.sub(_decoded_quote, html)
    stretch_end = last_brace = -1
    while start >= 0:
        if start >= stretch_end:
            index = bisect_right(edges, start)
            stretch_end = edges[index] if index < len(edges) else len(html)
            last_brace = html.rfind("}", start, stretch_end)
        end = (
            _chameleon_expression_end(decoded, start, last_brace + 1) if start < last_brace else -1
        )
        if end < 0 or not html[start + 2 : end - 1].strip():
            start = html.find("${", start + 2)
            continue
        is_fixed = (
            stretch_end in python_ends
            or _is_escaped(html, start)
            or html.find("string:", start, end) >= 0
        )
        found.append((start, end, is_fixed))
        start = html.find("${", end)
    return found


def mask_chameleon(html: str) -> tuple[str, list[MaskedMako]] | None:
    """Swap the `${}` expressions of a Chameleon template for markers, if they can be.

    One that holds only quotes has nothing to change, nor a place for its identity.
    """
    found = [
        (start, end, is_fixed)
        for start, end, is_fixed in chameleon_expressions(html)
        if _NOT_QUOTE_PATTERN.search(html, start + 2, end - 1)
    ]
    if not found:
        return html, []
    spans = [(start, end, "expression") for start, end, _ in found]
    fixed = {start for start, _, is_fixed in found if is_fixed}
    return _swap(html, spans, fixed, _MARKER_PREFIX, keep_quotes=True)


def _swap(
    html: str, spans: list[tuple[int, int, str]], fixed: set[int], prefix: str, *, keep_quotes: bool
) -> tuple[str, list[MaskedMako]] | None:
    """Put a stand-in in the place of each span. The lines of the fixed ones must not move.

    None means that text after an expression that never ends could read as
    the stand-in of one.
    """
    spans.sort()
    masked: list[MaskedMako] = []
    output: list[str] = []
    previous_end = 0
    for start, end, kind in spans:
        if start < previous_end:
            continue
        text = html[start:end]
        if kind == "expression":
            stand_in, marker = _expression_stand_in(text, len(masked), keep_quotes=keep_quotes)
            indent = None if start in fixed else _line_indent(html, start)
        else:
            marker = f"{prefix}{len(masked)}__"
            stand_in = _stand_in(kind, text, marker)
            indent = ""
        masked.append(MaskedMako(marker, text, kind, indent))
        output.extend((html[previous_end:start], stand_in))
        previous_end = end
    output.append(html[previous_end:])
    masked_html = "".join(output)
    expressions = sum(piece.kind == "expression" for piece in masked)
    if expressions and len(_EXPRESSION_STAND_IN_PATTERN.findall(masked_html)) != expressions:
        return None
    return masked_html, masked


def holds_mako(profile: str, source: str) -> bool:
    """Whether a script or style body holds Mako or Chameleon syntax.

    A beautifier would take it apart: `${x}` outside a backquoted string
    and a `<%block>` tag are not javascript. Under the mako profile any of
    it counts, since Mako evaluates a `${}` in a script before the browser
    sees it, and so does Chameleon under its own; under another one only a
    masked control line or comment does.
    """
    if _MARKER_PREFIX in source:
        return True
    return any(syntax in source for syntax in _SCRIPT_SYNTAX.get(profile, ()))


def _starts_with_mako_line(text: str) -> bool:
    return _MAKO_LINE_PATTERN.match(text) is not None


def _ends_with_mako_line(text: str) -> bool:
    return _MAKO_LINE_PATTERN.match(text[text.rfind("\n") + 1 :]) is not None


def _constant(text: str) -> Callable[[re.Match[str]], str]:
    """A replacement that puts the text back as it is, backslashes and all."""
    return lambda _match: text


def _restore_expressions(html: str, masked: list[MaskedMako]) -> str | None:
    """Put the expressions back, or None if their stand-ins are not all there.

    The lines of an expression after its first move as far as the formatter
    moved the line it starts on: python reads the lines inside brackets the
    same wherever they start. One that runs a string or a line continuation
    over lines goes back exactly as written.
    """
    waiting: defaultdict[str, deque[MaskedMako]] = defaultdict(deque)
    for piece in masked:
        if piece.kind == "expression":
            waiting[piece.marker].append(piece)
    if not waiting:
        return html

    def replace(piece: MaskedMako, indent: str) -> str:
        text = piece.text
        if piece.indent is None or "\n" not in text or _SPANS_LINES_PATTERN.search(text):
            return text
        if indent == piece.indent:
            return text
        first, *rest = text.split("\n")
        return "\n".join([
            first,
            *(
                indent + line[len(piece.indent) :]
                if line.strip() and line.startswith(piece.indent)
                else line
                for line in rest
            ),
        ])

    output: list[str] = []
    previous_end = 0
    indent = ""
    for stand_in in _EXPRESSION_STAND_IN_PATTERN.finditer(html):
        pieces = waiting.get(stand_in.group(1))
        if not pieces:
            return None
        before = html[previous_end : stand_in.start()]
        if "\n" in before:
            indent = _line_indent(before, len(before))
        elif not output:
            indent = _line_indent(html, stand_in.start())
        restored = replace(pieces.popleft(), indent)
        if "\n" in restored:
            # The next one may start on its last line.
            indent = _line_indent(restored, len(restored))
        output.extend((before, restored))
        previous_end = stand_in.end()
    if any(waiting.values()):
        return None
    output.append(html[previous_end:])
    return "".join(output)


def restore_mako(html: str, masked: list[MaskedMako]) -> str | None:
    """Put the masked Mako syntax back as it was written.

    A control line or a comment gets a line of its own again, at the
    indentation the formatter gave its marker, since Mako reads the line
    the same wherever it starts. The other lines of an expression move with
    its first, and anything else goes back exactly as written. None means
    the expressions could not all be put back.
    """
    restored = _restore_expressions(html, masked)
    if restored is None:
        return None
    html = restored
    for piece in masked:
        if piece.kind == "expression":
            continue
        if piece.kind == "attributes":
            html = re.sub(
                rf"[ \t\n]*{re.escape(piece.marker)}[ \t\n]*", _constant(piece.text), html, count=1
            )
            continue

        stand_in = re.search(
            rf"<!--{re.escape(piece.marker)}-->|\{{%[^%]*?{re.escape(piece.marker)}[ \t]*%\}}", html
        )
        if stand_in is None:
            continue
        start, end = stand_in.span()
        line_start = html.rfind("\n", 0, start) + 1
        line_end = html.find("\n", end)
        if line_end < 0:
            line_end = len(html)
        before = html[line_start:start]
        after = html[end:line_end]
        indent = before[: len(before) - len(before.lstrip(" \t"))]

        text = piece.text
        if _starts_with_mako_line(text):
            text = text.lstrip(" \t")
            if before.strip():
                text = f"\n{indent}{text}"
        if _ends_with_mako_line(piece.text) and after.strip():
            text = f"{text}\n{indent}{after.lstrip(' ')}"
            end = line_end
        html = html[:start] + text + html[end:]
    return html
