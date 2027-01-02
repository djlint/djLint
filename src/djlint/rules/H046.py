"""Rule H046: Check for a positive tabindex.

A positive tabindex moves an element ahead of everything that has none, so
the tab order no longer follows the page. Only a number the template writes
itself is judged: one from a template tag is not known here.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import regex as re

from djlint.formatter.tokenizer import tokenize_attributes
from djlint.helpers import (
    inside_ignored_linter_block,
    inside_ignored_rule,
    overlaps_ignored_block,
    tokenize_markup,
)
from djlint.lint import get_line
from djlint.patterns import compile_pattern

if TYPE_CHECKING:
    from collections.abc import Iterator
    from typing import Any, Final

    from djlint.formatter.tokenizer import AttributeToken, TagToken
    from djlint.settings import Config
    from djlint.types import LintError

_TABINDEX_PATTERN: Final = compile_pattern(r"(?<![-.:\w])tabindex(?![-.:\w])", re.I)
# Browsers read a number from the start of the value and ignore the rest.
_POSITIVE_PATTERN: Final = compile_pattern(r"[ \t\n\f\r]*\+?0*[1-9]")


def _tabindexes(html: str, token: TagToken) -> Iterator[AttributeToken]:
    """Yield each tabindex of the tag that a browser may use.

    Of an attribute written twice, the browser keeps the first. After a
    template tag the first may not be written, so the next one counts too.
    """
    conditional = False
    previous_end = token.name_end
    for attribute in tokenize_attributes(html, token.name_end, token.attributes_end):
        conditional = conditional or "{" in html[previous_end : attribute.start]
        previous_end = attribute.end
        if attribute.name.lower() == "tabindex":
            yield attribute
            if not conditional:
                return


def run(
    rule: dict[str, Any],
    config: Config,
    html: str,
    filepath: str,
    line_ends: list[dict[str, int]],
    *args: Any,
    **kwargs: Any,
) -> tuple[LintError, ...]:
    """Check for a positive tabindex."""
    errors: list[LintError] = []

    for token in tokenize_markup(html):
        if token.closing or token.declaration:
            continue

        # Reading the attributes is the slow part, and few tags have one.
        if not _TABINDEX_PATTERN.search(html, token.name_end, token.attributes_end):
            continue

        for attribute in _tabindexes(html, token):
            if (
                attribute.value_start is None
                or not _POSITIVE_PATTERN.match(html, attribute.value_start, attribute.value_end)
                or overlaps_ignored_block(config, html, attribute)
                or inside_ignored_rule(config, html, attribute, rule["name"])
                or inside_ignored_linter_block(config, html, attribute)
            ):
                continue

            errors.append({
                "code": rule["name"],
                "line": get_line(token.start, line_ends),
                "end": get_line(token.end, line_ends),
                "match": html[token.start : token.end].strip()[:20],
                "message": rule["message"],
            })
            break

    return tuple(errors)
