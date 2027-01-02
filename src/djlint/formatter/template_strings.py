"""Keep text that looks like a tag from being read as one.

A string in a template tag may hold a delimiter, as in `{{ f("}}") }}` or
`{% if a == "{{" %}`. The formatter looks for the delimiters themselves, so it
would end the tag in the string, or start one there and space it. The braces in
strings are swapped for characters that mean nothing to it, one for one so that
no line changes its length, and put back afterwards.

Markup in a `<title>` is text as well, and so is a `<script>` in an attribute
value, as in `placeholder="Paste your <script>"`. The "<" of such a tag is
swapped the same way, or it would open an element and hide what follows it.

The linter does the same, and also swaps the quotes of a tag written in an
attribute with the same quotes, as in `title="{% trans "Next >" %}"`: its rules
read an attribute value from one quote to the next.

What is in a `{% verbatim %}` or a `{% raw %}` block is text too, so a tag there
may open a block that nothing closes, as in `{% raw %}{% if x %}{% endraw %}`, or
be only the start of one, as in `{% raw %}{{ {% endraw %}`. The formatter gets the
braces of such a tag swapped as well, or it would indent everything after the
block by it.

The text of a `{% trans %}` block of Jinja or Twig is what its translation is looked
up by, so the formatter has to leave it as written. It gets a letter of the tags of
such a block swapped, which tells them from Django's `{% trans "a" %}`.
"""

from __future__ import annotations

from bisect import bisect_right
from functools import partial
from typing import TYPE_CHECKING

import regex as re

from djlint.const import KEPT_LINE_BREAK, KEPT_TRANS, TAG_ATTRIBUTES
from djlint.helpers import RE_FLAGS_ISX, RE_FLAGS_IX, ignored_block_spans, quoted_attribute_values
from djlint.patterns import compile_pattern

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator
    from typing import Final

    from djlint.settings import Config

# What stands for a brace: symbols repr() and json.dumps() print as they are.
_HOLD_BRACES: Final = str.maketrans("{}", "\u29fc\u29fd")
# What stands for the "<" of a tag that is text, a symbol for the same reason. None
# of the symbols has a name as a character reference.
_HELD_TAG_START: Final = "\u29d8"
# What stands for a quote: noncharacters, which HTML does not allow in a page.
_HOLD_QUOTES: Final = str.maketrans("\"'", "\ufdd0\ufdd1")
_RESTORE: Final = str.maketrans(
    f"\u29fc\u29fd{_HELD_TAG_START}\ufdd0\ufdd1{KEPT_TRANS[0]}{KEPT_LINE_BREAK}", "{}<\"'t\n"
)
# One of them in the template, also as an escape or a character reference,
# would come back as what it stands for.
_HELD_CHARACTER_PATTERN: Final = compile_pattern(
    rf"[\u29fc\u29fd{_HELD_TAG_START}\ufdd0\ufdd1{KEPT_TRANS[0]}{KEPT_LINE_BREAK}]"
    r"|(?:\\[ux]?\{?|&#x)0*(?:29(?:d8|f[cd])|fdd[0-3])|&#0*(?:107(?:12|4[89])|6497[6-9])",
    re.IGNORECASE,
)

# A quote after a word starts no string, as in "it's", except after an operator, nor
# does an escaped one.
_STRING: Final = r"""
    (?:(?<![\w\\])|(?<=\b(?:and|elif|else|if|in|is|matches|not|or|with)))
    (?:"(?:\\.|[^"\\])*+"|'(?:\\.|[^'\\])*+'|`[^`]*+`)
"""
_STRING_PATTERN: Final = compile_pattern(_STRING, RE_FLAGS_ISX)


def _braces(depth: int) -> str:
    """Match braces with braces in them down to a depth, strings read whole.

    There is a limit because a recursive pattern would read a run of unclosed
    ones to the end of the file from each.
    """
    nested = rf"|{_braces(depth - 1)}" if depth else ""
    return rf"\{{(?:{_STRING}|[^{{}}]{nested})*+\}}"


# Comments and raw blocks come first: a quote in one is text. One left open goes
# on to the end, so a run of them is read once. A tag ends at the first delimiter
# outside a string and the braces of a dict, and one left open ends at the next
# opener.
_TEMPLATE_TAG: Final = rf"""
      \{{\#.*?(?:\#\}}|\Z)
    | \{{\{{[-~]?!--.*?(?:--[-~]?\}}\}}|\Z)
    | \{{\{{[-~]?!.*?(?:\}}\}}|\Z)
    | \{{\{{-?\s*/\*.*?(?:\*/\s*-?\}}\}}|\Z)
    | \{{%[-+]?\s*(?P<raw>comment|raw|verbatim)\b.*?
      (?:(?P<raw_end>\{{%[-+]?\s*end(?P=raw)\b)|\Z)
    | \{{\{{\{{\{{\s*(?P<block>[^\s{{}}/]+).*?(?:\{{\{{\{{\{{/(?P=block)\}}|\Z)
    | (?P<tag>
          \{{%(?:{_STRING}|(?!%\}}|\{{%|\{{\{{).)*+%\}}
        | \{{\{{(?:{_STRING}|{_braces(2)}|(?!\}}\}}|\{{%|\{{\{{).)*+\}}\}}
      )
"""
_TEMPLATE_TAG_PATTERN: Final = compile_pattern(_TEMPLATE_TAG, RE_FLAGS_ISX)

_TRANS_TAG_PATTERN: Final = compile_pattern(
    r"\{%[-+~]?\s*(?P<end>end)?(?P<name>trans)\b(?P<arguments>.*)", re.DOTALL
)
# Jinja trims the text itself. `trimmed=x` is a variable of that name, and `a=trimmed`
# the value of one.
_TRIMMED_PATTERN: Final = compile_pattern(r"(?:^|,)\s*trimmed\b(?!\s*=)")

_NAME_END: Final = r"(?![-.:\w])"
_VERBATIM_ELEMENT: Final = rf"(?:pre|script|style|textarea|title){_NAME_END}"
# The "<" of a tag in a title. A djlint comment there still does its work.
_TITLE_TAG_START_PATTERN: Final = compile_pattern(
    r"(?P<template>" + _TEMPLATE_TAG + r")|<(?=/?[a-z]|!--(?!\s*djlint:))", RE_FLAGS_ISX
)
_VERBATIM_TAG_START_PATTERN: Final = compile_pattern(rf"<(?=/?{_VERBATIM_ELEMENT})", re.IGNORECASE)
# Few templates have a tag in either place, and reading all the tags of the
# others to find none would take time.
_MAY_HOLD_TAGS_PATTERN: Final = compile_pattern(
    rf"""
      <title{_NAME_END}(?:(?!</?title{_NAME_END}).)*?<(?!/?title{_NAME_END})(?:/?[a-z]|!--)
    | =\s*+(?:"[^"]*<{_VERBATIM_ELEMENT}|'[^']*<{_VERBATIM_ELEMENT})
    """,
    RE_FLAGS_ISX,
)
# Template tags, comments and code are read whole, and so is the text of the raw
# text elements. A title with another title in it was never closed, so where its
# text ends is not known.
_MARKUP_PATTERN: Final = compile_pattern(
    rf"""
      {_TEMPLATE_TAG}
    | <!--.*?(?:-->|\Z)
    | <\?.*?(?:\?>|\Z)
    | <%(?!\w).*?(?:%>|\Z)
    | (?P<opening><title{_NAME_END}{TAG_ATTRIBUTES}(?<!/)>)
      (?P<title>(?:{_TEMPLATE_TAG}|(?!</?title{_NAME_END}).)*+)(?=</title{_NAME_END})
    | (?P<opening><(?P<name>script|style|textarea){_NAME_END}{TAG_ATTRIBUTES}>)
      .*?(?:(?=</(?P=name){_NAME_END})|\Z)
    | (?P<opening><(?P<opened>[a-z][-.:\w]*+){TAG_ATTRIBUTES}>)
    | </(?P<closed>svg|foreignobject){_NAME_END}
    """,
    RE_FLAGS_ISX,
)


# What opens a tag or a comment in a raw block, and what closes each kind of
# comment, by the last character of what opens it.
_RAW_BLOCK_OPENING_PATTERN: Final = compile_pattern(
    r"(?P<comment>\{\#|\{\{[-~]?!(?:--)?|\{\{-?[ \t]*/\*)|\{[{%]"
)
_COMMENT_CLOSE_PATTERNS: Final = {
    "#": compile_pattern(r"\#\}"),
    "!": compile_pattern(r"\}\}"),
    "-": compile_pattern(r"--[-~]?\}\}"),
    "*": compile_pattern(r"\*/\s*-?\}\}"),
}
# A tag in a raw block, on one line. One left open ends at the next opener of its
# kind, while one of the other kind is part of it, as in `{% if a {{ b }} %}`.
_LINE_STRING: Final = _STRING.replace("[^", r"[^\n")
_RAW_BLOCK_TAG_PATTERN: Final = compile_pattern(
    rf"""
      \{{%(?:{_LINE_STRING}|(?!%\}}|\{{%).)*+%\}}
    | \{{\{{(?:{_LINE_STRING}|(?!\}}\}}|\{{\{{).)*+\}}\}}
    """,
    RE_FLAGS_IX,
)
# A tag that goes on after its line, and the first line that closes one before it
# opens another, as the indenter reads them.
_MULTILINE_TAG_OPEN_PATTERN: Final = compile_pattern(
    r"(?:\{\{|\{%)(?:(?!\}\}|%\}|\{\{|\{%).)*(?=\n)"
)
_MULTILINE_TAG_CLOSE_PATTERN: Final = compile_pattern(
    r"^(?:(?!\{\{|\{%).)*?(?:\}\}|%\})", re.MULTILINE
)


def _hold_string(match: re.Match[str]) -> str:
    return match.group().translate(_HOLD_BRACES)


def _comments_left_open(html: str, body_start: int, body_end: int) -> Iterator[tuple[int, int]]:
    """Find what opens a comment in a raw block after the last end of one of its kind."""
    last_ends: dict[str, int] = {}
    for opening in _RAW_BLOCK_OPENING_PATTERN.finditer(html, body_start, body_end):
        if opening["comment"] is None:
            continue
        kind = opening["comment"][-1]
        if kind not in last_ends:
            ends = _COMMENT_CLOSE_PATTERNS[kind].finditer(html, opening.end(), body_end)
            last_ends[kind] = max((end.start() for end in ends), default=-1)
        if last_ends[kind] < opening.end():
            yield opening.span()


def _hold_spans(html: str, spans: list[tuple[int, int]]) -> str:
    """Swap the braces in these spans, which may overlap, as a string and a tag in it."""
    parts: list[str] = []
    position = 0
    for start, end in sorted(spans):
        if end > position:
            swapped = html[max(start, position) : end].translate(_HOLD_BRACES)
            parts += html[position:start], swapped
            position = end
    return "".join((*parts, html[position:]))


def _raw_block_tags(
    html: str,
    position: int,
    body_end: int,
    ignored_blocks: list[tuple[int, int]],
    held: list[tuple[int, int]],
) -> Iterator[tuple[int, int, int]]:
    """Find the whole tags in the body of a raw block, as the indenter reads them.

    Each comes after the index of the ignored block it is in, -1 for none. What
    is in a string, in a comment or in another tag is only text, and so is a tag
    or a comment that nothing in the body closes: where those are goes to `held`.
    """
    # Once nothing closes a tag, or a kind of comment in an ignored block, nothing
    # closes a later one, so a run of them is looked up once.
    never_closed: set[tuple[int, str]] = set()
    one_line_block = -1
    while opening := _RAW_BLOCK_OPENING_PATTERN.search(html, position, body_end):
        start, position = opening.span()
        index = bisect_right(ignored_blocks, (start, len(html))) - 1
        if index >= 0 and ignored_blocks[index][1] <= start:
            index = -1
        block_end = body_end if index < 0 else min(ignored_blocks[index][1], body_end)
        if index not in {-1, one_line_block}:
            if html.find("\n", start, block_end) >= 0:
                # The indenter reads no tag in an ignored block of several lines.
                position = block_end
                continue
            one_line_block = index
        closes = None
        if opening["comment"] is not None:
            kind = opening["comment"][-1]
            if (index, kind) not in never_closed:
                closes = _COMMENT_CLOSE_PATTERNS[kind].search(html, position, block_end)
            if closes is None:
                never_closed.add((index, kind))
                held.append((start, position))
            else:
                held.append((position, closes.start()))
                position = closes.end()
            continue

        if tag := _RAW_BLOCK_TAG_PATTERN.match(html, start, block_end):
            position = tag.end()
        else:
            first_line = _MULTILINE_TAG_OPEN_PATTERN.match(html, start, block_end)
            if first_line and (index, "{") not in never_closed:
                closes = _MULTILINE_TAG_CLOSE_PATTERN.search(html, first_line.end(), body_end)
                if closes is None:
                    never_closed.add((index, "{"))
            if closes is None:
                held.append((start, position))
                continue
            for inner in _RAW_BLOCK_OPENING_PATTERN.finditer(html, position, closes.start()):
                inner_tag = _RAW_BLOCK_TAG_PATTERN.match(html, inner.start(), closes.start())
                held.append((inner_tag or inner).span())
            position = closes.end()
        held += [string.span() for string in _STRING_PATTERN.finditer(html, start, position)]
        yield index, start, position


def _hold_unbalanced_tags(config: Config, html: str, raw_bodies: list[tuple[int, int]]) -> str:
    """Swap the braces of the tags in raw blocks that belong to no whole block.

    One opens a block that its raw block does not close, closes one that it
    does not open, or is a branch, as `{% else %}`, of such a block. A block that
    is opened and closed in a raw block is left as it is, and is laid out like
    any other.
    """
    # Left as it is, one would be read as a comment that ends after the raw block,
    # with all that is between as its text.
    html = _hold_spans(
        html, [span for body in raw_bodies for span in _comments_left_open(html, *body)]
    )
    ignored_blocks = ignored_block_spans(config, html)
    held: list[tuple[int, int]] = []
    for body_start, body_end in raw_bodies:
        # The tag that opens each block, with the branches of the block. A tag in a
        # comment, a script or another ignored block is apart from what is around it.
        opened: dict[int, list[list[tuple[int, int]]]] = {}
        for index, start, end in _raw_block_tags(html, body_start, body_end, ignored_blocks, held):
            blocks = opened.setdefault(index, [])
            if config.template_unindent_imx_pattern.match(html, start):
                if blocks:
                    blocks.pop()
                else:
                    held.append((start, end))
            elif config.template_indent_imx_pattern.match(html, start):
                blocks.append([(start, end)])
            elif config.tag_unindent_line_ix_pattern.match(html, start):
                if blocks:
                    blocks[-1].append((start, end))
                else:
                    held.append((start, end))
        for blocks in opened.values():
            for tags in blocks:
                held += tags
    return _hold_spans(html, held)


def _hold_tag(
    raw_bodies: list[tuple[int, int]] | None,
    trans_tags: list[re.Match[str]] | None,
    match: re.Match[str],
) -> str:
    """Swap the braces in the strings of a tag.

    Also note where the body of a raw block is, and the trans tags.
    """
    if match["tag"] is not None:
        if trans_tags is not None and (
            trans_tag := _TRANS_TAG_PATTERN.match(match.string, match.start(), match.end())
        ):
            trans_tags.append(trans_tag)
        return _STRING_PATTERN.sub(_hold_string, match.group())
    if (
        raw_bodies is not None
        and match["raw_end"] is not None
        and match["raw"].lower() != "comment"
    ):
        body_end = match.start("raw_end")
        opening_end = match.string.find("%}", match.start(), body_end)
        if opening_end >= 0:
            raw_bodies.append((opening_end + 2, body_end))
    return match.group()


def _keep_trans_blocks(html: str, trans_tags: list[re.Match[str]]) -> str:
    """Mark the trans tags that open and end a block to leave as written."""
    parts: list[str] = []
    position = 0
    opening: re.Match[str] | None = None
    for tag in trans_tags:
        if tag["end"] is None:
            is_trimmed = _TRIMMED_PATTERN.search(_STRING_PATTERN.sub("", tag["arguments"]))
            opening = None if is_trimmed else tag
        elif opening is not None:
            end_tag = tag.string[tag.start() : tag.end()].replace("trans", KEPT_TRANS, 1)
            parts += (
                html[position : opening.start("name")],
                KEPT_TRANS,
                html[opening.end("name") : tag.start()],
                end_tag.replace("\n", KEPT_LINE_BREAK),
            )
            position = tag.end()
            opening = None
    return "".join((*parts, html[position:]))


def _hold_title_tag(match: re.Match[str]) -> str:
    return match["template"] or _HELD_TAG_START


def _hold_tags_in_text(html: str) -> str:
    """Swap the "<" of the tags in titles, and of verbatim elements in attribute values.

    The title of an svg is left alone: it can hold markup. The last tag that
    enters or leaves one tells, not a count of them, since each branch of a
    condition may open the same svg.
    """
    if not _MAY_HOLD_TAGS_PATTERN.search(html):
        return html
    parts: list[str] = []
    position = 0
    in_svg = False
    for match in _MARKUP_PATTERN.finditer(html):
        if match["closed"] is not None:
            in_svg = match["closed"].lower() != "svg"
        if match["opening"] is None:
            continue
        name = (match["opened"] or "").lower()
        if name in {"svg", "foreignobject"} and not match["opening"].endswith("/>"):
            in_svg = name == "svg"
        start, end = match.span("opening")
        parts += (
            html[position : start + 1],
            _VERBATIM_TAG_START_PATTERN.sub(_HELD_TAG_START, html[start + 1 : end]),
        )
        position = end
        if match["title"] and not in_svg:
            parts.append(_TITLE_TAG_START_PATTERN.sub(_hold_title_tag, match["title"]))
            position = match.end("title")
    return "".join((*parts, html[position:]))


def hold_text(html: str, config: Config | None = None) -> tuple[str, bool]:
    """Swap the braces in strings and the "<" of tags that are text; tell if any were.

    With the config, which the formatter gives, the braces of the tags in raw
    blocks that belong to no whole block are swapped too, and a letter of the tags of
    trans blocks, unless trans is in `custom_blocks`, which asks to lay them out.
    """
    if _HELD_CHARACTER_PATTERN.search(html):
        return html, False
    # Each swap is one character for one, so a body stays where it is found.
    raw_bodies: list[tuple[int, int]] | None = None if config is None else []
    trans_tags: list[re.Match[str]] | None = None
    if (
        config is not None
        and "endtrans" in html
        and r"|trans\b" not in config.custom_blocks.lower()
    ):
        trans_tags = []
    held = _hold_tags_in_text(
        _TEMPLATE_TAG_PATTERN.sub(partial(_hold_tag, raw_bodies, trans_tags), html)
    )
    if trans_tags:
        held = _keep_trans_blocks(held, trans_tags)
    if config is not None and raw_bodies:
        held = _hold_unbalanced_tags(config, held, raw_bodies)
    return held, held != html


def _hold_tag_starts(html: str, spans: Iterable[tuple[int, int]]) -> str:
    """Swap each "<" in the spans, which are in order, as one of a tag that is text."""
    parts: list[str] = []
    position = 0
    for start, end in spans:
        parts += html[position:start], html[start:end].replace("<", _HELD_TAG_START)
        position = end
    return "".join((*parts, html[position:]))


def hold_text_for_rules(html: str, expressions: Iterable[tuple[int, int]] = ()) -> tuple[str, str]:
    """Return the template for the rules about template tags, and about markup.

    The first has what `hold_text()` swaps. The second also has the quotes
    in an attribute value that holds its own quote; both kinds are, or the
    apostrophe in `"{% trans "it's" %}"` would open a string. A "<" in one of
    the expressions, which are in order, is swapped there too.
    """
    if _HELD_CHARACTER_PATTERN.search(html):
        return html, html
    html, _ = hold_text(html)
    markup = _hold_tag_starts(html, expressions)
    if "{{" not in html and "{%" not in html:
        return html, markup
    parts: list[str] = []
    position = 0
    for value in quoted_attribute_values(html):
        start, end = value.span("value")
        if html.find(html[start], start + 1, end - 1) >= 0:
            parts += (
                markup[position : start + 1],
                markup[start + 1 : end - 1].translate(_HOLD_QUOTES),
            )
            position = end - 1
    return html, "".join((*parts, markup[position:])) if parts else markup


def restore_text(html: str) -> str:
    """Put what was swapped back."""
    return html.translate(_RESTORE)
