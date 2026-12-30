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
"""

from __future__ import annotations

from bisect import bisect_right
from functools import partial
from typing import TYPE_CHECKING

import regex as re

from djlint.const import TAG_ATTRIBUTES
from djlint.helpers import RE_FLAGS_IMX, RE_FLAGS_ISX, ignored_block_spans, quoted_attribute_values
from djlint.patterns import compile_pattern

if TYPE_CHECKING:
    from typing import Final

    from djlint.settings import Config

# What stands for a brace: symbols repr() and json.dumps() print as they are.
_HOLD_BRACES: Final = str.maketrans("{}", "\u29fc\u29fd")
# What stands for the "<" of a tag that is text, a symbol for the same reason. None
# of the symbols has a name as a character reference.
_HELD_TAG_START: Final = "\u29d8"
# What stands for a quote: noncharacters, which HTML does not allow in a page.
_HOLD_QUOTES: Final = str.maketrans("\"'", "\ufdd0\ufdd1")
_RESTORE: Final = str.maketrans(f"\u29fc\u29fd{_HELD_TAG_START}\ufdd0\ufdd1", "{}<\"'")
# One of them in the template, also as an escape or a character reference,
# would come back as what it stands for.
_HELD_CHARACTER_PATTERN: Final = compile_pattern(
    rf"[\u29fc\u29fd{_HELD_TAG_START}\ufdd0\ufdd1]"
    r"|(?:\\[ux]?\{?|&#x)0*29(?:d8|f[cd])|&#0*107(?:12|4[89])",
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


# A tag or a comment in a raw block, which ends at its first closing delimiter
# outside a string of the line, or with its line.
_LINE_STRING: Final = _STRING.replace("[^", r"[^\n")
_RAW_BLOCK_TAG_PATTERN: Final = compile_pattern(
    rf"""
      \{{\#.*?(?:(?P<closed>\#\}})|$)
    | (?P<comment>\{{\{{[-~]?!--).*?(?:(?P<closed>--[-~]?\}}\}})|$)
    | (?P<comment>\{{\{{[-~]?!).*?(?:(?P<closed>\}}\}})|$)
    | (?P<comment>\{{\{{-?[ \t]*/\*).*?(?:(?P<closed>\*/[ \t]*-?\}}\}})|$)
    | \{{%(?:{_LINE_STRING}|(?!%\}}).)*+(?:(?P<closed>%\}})|$)
    | \{{\{{(?:{_LINE_STRING}|(?!\}}\}}).)*+(?:(?P<closed>\}}\}})|$)
    """,
    RE_FLAGS_IMX,
)
# A tag left open on its line, and the line that closes one, as the indenter has
# them.
_MULTILINE_TAG_OPEN_PATTERN: Final = compile_pattern(r"(?:\{\{|\{%)(?:(?!\}\}|%\}|\{\{|\{%).)*$")
_MULTILINE_TAG_CLOSE_PATTERN: Final = compile_pattern(
    r"^(?:(?!\{\{|\{%).)*?(?:\}\}|%\})", re.MULTILINE
)


def _hold_string(match: re.Match[str]) -> str:
    return match.group().translate(_HOLD_BRACES)


def _hold_unbalanced_tags(config: Config, html: str, raw_bodies: list[tuple[int, int]]) -> str:
    """Swap the braces of the tags in raw blocks that belong to no whole block.

    One opens a block that its raw block does not close, closes one that it
    does not open, or is a branch, as `{% else %}`, of such a block. A tag or a
    comment that nothing in its raw block closes is swapped too, and so is what is
    in a string or a comment, and a tag written inside another. A block that is opened and closed in a raw
    block is left as it is, and is laid out like any other.
    """
    ignored_blocks: list[tuple[int, int]] | None = None
    unbalanced: list[tuple[int, int]] = []
    for body_start, body_end in raw_bodies:
        # The tag that opens each block, with the branches of the block. What is in
        # a comment, a script or another block that is left alone is apart from what
        # is around it, which is under -1.
        opened: dict[int, list[list[tuple[int, int]]]] = {}
        # Once nothing closes a tag, nothing closes a later one, so a run of them is
        # looked up once.
        tags_may_close = comments_may_close = True
        position = body_start
        while match := _RAW_BLOCK_TAG_PATTERN.search(html, position, body_end):
            start, end = match.span()
            position = end
            if html[start + 1] == "#":
                if match["closed"] is None:
                    closing = html.find("#}", end, body_end) if comments_may_close else -1
                    comments_may_close = closing >= 0
                    if closing < 0:
                        unbalanced.append((start, end))
                    else:
                        position = closing
                continue
            if ignored_blocks is None:
                ignored_blocks = ignored_block_spans(config, html)
            index = bisect_right(ignored_blocks, (start, len(html))) - 1
            if index >= 0 and ignored_blocks[index][1] <= start:
                index = -1
            if match["closed"] is None:
                if index >= 0:
                    # It ends with the block, which may itself be a comment.
                    position = min(ignored_blocks[index][1], body_end)
                    if position <= end:
                        # On one line, the indenter would read it past the block.
                        unbalanced.append((start, position))
                        continue
                else:
                    closes = None
                    if tags_may_close and _MULTILINE_TAG_OPEN_PATTERN.fullmatch(html, start, end):
                        # The first line that closes a tag before it opens another
                        # does, as for the indenter.
                        closes = _MULTILINE_TAG_CLOSE_PATTERN.search(html, end, body_end)
                        tags_may_close = closes is not None
                    if closes is None:
                        unbalanced.append((start, end))
                        continue
                    inner_tags = _RAW_BLOCK_TAG_PATTERN.finditer(html, end, closes.start())
                    unbalanced += [inner_tag.span() for inner_tag in inner_tags]
                    position = end = closes.end()
            if match["comment"] is None:
                strings = _STRING_PATTERN.finditer(html, start, end)
                unbalanced += [string.span() for string in strings]
            elif match["closed"] is not None:
                # A quote in a comment is text, and so is a tag, which not every
                # profile knows.
                unbalanced.append((match.end("comment"), match.start("closed")))
            blocks = opened.setdefault(index, [])
            if config.template_unindent_imx_pattern.match(html, start):
                if blocks:
                    blocks.pop()
                else:
                    unbalanced.append((start, end))
            elif config.template_indent_imx_pattern.match(html, start):
                blocks.append([(start, end)])
            elif config.tag_unindent_line_ix_pattern.match(html, start):
                if blocks:
                    blocks[-1].append((start, end))
                else:
                    unbalanced.append((start, end))
        for blocks in opened.values():
            for tags in blocks:
                unbalanced += tags
    if not unbalanced:
        return html

    parts: list[str] = []
    position = 0
    for start, end in sorted(unbalanced):
        # They may overlap, as a tag inside another that is swapped whole.
        if end > position:
            swapped = html[max(start, position) : end].translate(_HOLD_BRACES)
            parts += html[position:start], swapped
            position = end
    return "".join((*parts, html[position:]))


def _hold_tag(raw_bodies: list[tuple[int, int]] | None, match: re.Match[str]) -> str:
    """Swap the braces in the strings of a tag, and note where the body of a raw block is."""
    if match["tag"] is not None:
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
    blocks that belong to no whole block are swapped too.
    """
    if _HELD_CHARACTER_PATTERN.search(html):
        return html, False
    # Each swap is one character for one, so a body stays where it is found.
    raw_bodies: list[tuple[int, int]] | None = None if config is None else []
    held = _hold_tags_in_text(_TEMPLATE_TAG_PATTERN.sub(partial(_hold_tag, raw_bodies), html))
    if config is not None and raw_bodies:
        held = _hold_unbalanced_tags(config, held, raw_bodies)
    return held, held != html


def hold_text_for_rules(html: str) -> tuple[str, str]:
    """Return the template for the rules about template tags, and about markup.

    The first has what `hold_text()` swaps. The second also has the quotes
    in an attribute value that holds its own quote; both kinds are, or the
    apostrophe in `"{% trans "it's" %}"` would open a string.
    """
    if _HELD_CHARACTER_PATTERN.search(html):
        return html, html
    html, _ = hold_text(html)
    if "{{" not in html and "{%" not in html:
        return html, html
    parts: list[str] = []
    position = 0
    for value in quoted_attribute_values(html):
        start, end = value.span("value")
        if html.find(html[start], start + 1, end - 1) >= 0:
            parts += html[position : start + 1], html[start + 1 : end - 1].translate(_HOLD_QUOTES)
            position = end - 1
    return html, "".join((*parts, html[position:])) if parts else html


def restore_text(html: str) -> str:
    """Put what was swapped back."""
    return html.translate(_RESTORE)
