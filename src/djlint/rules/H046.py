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
    from typing import Any, Final

    from djlint.formatter.tokenizer import TagToken
    from djlint.settings import Config
    from djlint.types import LintError

_TABINDEX_PATTERN: Final = compile_pattern(r"(?<![-.:\w])tabindex(?![-.:\w])", re.I)
# Browsers read a number from the start of the value and ignore the rest.
_POSITIVE_PATTERN: Final = compile_pattern(r"[ \t\n\f\r]*\+?0*[1-9]")


def _has_positive_tabindex(html: str, token: TagToken) -> bool:
    """Whether the tag has a tabindex of 1 or more, in any template branch.

    Of an attribute written twice, the browser keeps the first. A template
    tag before the first may make it conditional, so the next one counts too.
    """
    for attribute in tokenize_attributes(html, token.name_end, token.attributes_end):
        if attribute.name.lower() != "tabindex":
            continue
        if attribute.value_start is not None and _POSITIVE_PATTERN.match(
            html, attribute.value_start, attribute.value_end
        ):
            return True
        if "{" not in html[token.name_end : attribute.start]:
            return False
    return False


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

        if not _has_positive_tabindex(html, token):
            continue

        if (
            overlaps_ignored_block(config, html, token)
            or inside_ignored_rule(config, html, token, rule["name"])
            or inside_ignored_linter_block(config, html, token)
        ):
            continue

        errors.append({
            "code": rule["name"],
            "line": get_line(token.start, line_ends),
            "end": get_line(token.end, line_ends),
            "match": html[token.start : token.end].strip()[:20],
            "message": rule["message"],
        })

    return tuple(errors)
