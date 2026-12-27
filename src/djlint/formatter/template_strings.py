"""Keep what the strings of template tags hold from being read as markup.

A string in a template tag may hold a delimiter, as in `{{ f("}}") }}` or
`{% if a == "{{" %}`. The formatter looks for the delimiters themselves, so it
would end the tag in the string, or start one there and space it. The braces in
strings are swapped for characters that mean nothing to it, one for one so that
no line changes its length, and put back afterwards.

The linter does the same, and also swaps the quotes of a tag written in an
attribute with the same quotes, as in `title="{% trans "Next >" %}"`: its rules
read an attribute value from one quote to the next.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import regex as re

from djlint.helpers import RE_FLAGS_ISX, quoted_attribute_values
from djlint.patterns import compile_pattern

if TYPE_CHECKING:
    from typing import Final

# What stands for a brace: symbols repr() and json.dumps() print as they are.
_HOLD_BRACES: Final = str.maketrans("{}", "\u29fc\u29fd")
# What stands for a quote: noncharacters, which HTML does not allow in a page.
_HOLD_QUOTES: Final = str.maketrans("\"'", "\ufdd0\ufdd1")
_RESTORE: Final = str.maketrans("\u29fc\u29fd\ufdd0\ufdd1", "{}\"'")
# One of them in the template, also as an escape or a character reference,
# would come back as what it stands for.
_HELD_CHARACTER_PATTERN: Final = compile_pattern(
    r"[\u29fc\u29fd\ufdd0\ufdd1]|29f[cd]|1074[89]", re.IGNORECASE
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
_TAG_PATTERN: Final = compile_pattern(
    rf"""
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
    """,
    RE_FLAGS_ISX,
)


def _hold_string(match: re.Match[str]) -> str:
    return match.group().translate(_HOLD_BRACES)


def _hold_tag(match: re.Match[str]) -> str:
    if match["tag"] is None:
        return match.group()
    return _STRING_PATTERN.sub(_hold_string, match.group())


def hold_string_braces(html: str) -> tuple[str, bool]:
    """Swap the braces in the strings of template tags; tell if any were."""
    if _HELD_CHARACTER_PATTERN.search(html):
        return html, False
    held = _TAG_PATTERN.sub(_hold_tag, html)
    return held, held != html


def hold_strings_for_rules(html: str) -> tuple[str, str]:
    """Return the template for the rules about template tags, and about markup.

    The first has the braces in strings swapped. The second also has the quotes
    in an attribute value that holds its own quote; both kinds are, or the
    apostrophe in `"{% trans "it's" %}"` would open a string.
    """
    if ("{{" not in html and "{%" not in html) or _HELD_CHARACTER_PATTERN.search(html):
        return html, html
    html, _ = hold_string_braces(html)
    parts: list[str] = []
    position = 0
    for value in quoted_attribute_values(html):
        start, end = value.span("value")
        if html.find(html[start], start + 1, end - 1) >= 0:
            parts += html[position : start + 1], html[start + 1 : end - 1].translate(_HOLD_QUOTES)
            position = end - 1
    return html, "".join((*parts, html[position:])) if parts else html


def restore_strings(html: str) -> str:
    """Put what was swapped back."""
    return html.translate(_RESTORE)
