"""Keep the braces in a template tag's strings out of the formatter's hands.

A string in a template tag may hold a delimiter, as in `{{ f("}}") }}` or
`{% if a == "{{" %}`. The formatter looks for the delimiters themselves, so it
would end the tag in the string, or start one there and space it. The braces in
strings are swapped for characters that mean nothing to it, one for one so that
no line changes its length, and put back afterwards.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import regex as re

from djlint.helpers import RE_FLAGS_ISX
from djlint.patterns import compile_pattern

if TYPE_CHECKING:
    from typing import Final

# What stands for a brace: symbols repr() and json.dumps() print as they are.
_HOLD: Final = str.maketrans("{}", "\u29fc\u29fd")
_RESTORE: Final = str.maketrans("\u29fc\u29fd", "{}")
# One of them in the template, also as an escape or a character reference,
# would come back as a brace.
_HELD_CHARACTER_PATTERN: Final = compile_pattern(r"[\u29fc\u29fd]|29f[cd]|1074[89]", re.IGNORECASE)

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
    return match.group().translate(_HOLD)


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


def restore_string_braces(html: str) -> str:
    """Put the swapped braces back."""
    return html.translate(_RESTORE)
