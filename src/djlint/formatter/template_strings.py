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
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import regex as re

from djlint.const import TAG_ATTRIBUTES
from djlint.helpers import RE_FLAGS_ISX, quoted_attribute_values
from djlint.patterns import compile_pattern

if TYPE_CHECKING:
    from typing import Final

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

# A quote after a word starts no string, as in "it's", except after an operator.
_STRING: Final = r"""
    (?:(?<!\w)|(?<=\b(?:and|elif|else|if|in|is|matches|not|or|with)))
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
      (?:\{{%[-+]?\s*end(?P=raw)\b|\Z)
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


def _hold_string(match: re.Match[str]) -> str:
    return match.group().translate(_HOLD_BRACES)


def _hold_tag(match: re.Match[str]) -> str:
    if match["tag"] is None:
        return match.group()
    return _STRING_PATTERN.sub(_hold_string, match.group())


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


def hold_text(html: str) -> tuple[str, bool]:
    """Swap the braces in strings and the "<" of tags that are text; tell if any were."""
    if _HELD_CHARACTER_PATTERN.search(html):
        return html, False
    held = _hold_tags_in_text(_TEMPLATE_TAG_PATTERN.sub(_hold_tag, html))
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
