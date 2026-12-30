"""Rule H048: Check for an aria attribute the specification does not define.

A misspelled aria attribute does nothing at all: no browser or screen
reader reports it, and the markup keeps the look of having been made
accessible. Only a plain `aria-` name is judged, so a binding written by a
framework, as in `:aria-label` or `[attr.aria-label]`, is left alone, and
so is a name a template tag writes a part of, as in `aria-{{ state }}`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import regex as re

from djlint.const import HTML_ARIA_ATTRIBUTE_NAMES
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

    from djlint.settings import Config
    from djlint.types import LintError

_ARIA_NAME_PATTERN: Final = compile_pattern(r"(?<![-.:\w])aria-", re.I)


def run(
    rule: dict[str, Any],
    config: Config,
    html: str,
    filepath: str,
    line_ends: list[dict[str, int]],
    *args: Any,
    **kwargs: Any,
) -> tuple[LintError, ...]:
    """Check for an aria attribute the specification does not define."""
    errors: list[LintError] = []

    for token in tokenize_markup(html):
        if token.closing or token.declaration:
            continue

        if not _ARIA_NAME_PATTERN.search(html, token.name_end, token.attributes_end):
            continue

        ignored = None
        for attribute in tokenize_attributes(html, token.name_end, token.attributes_end):
            name = attribute.name.lower()
            if not name.startswith("aria-") or "{" in name or name in HTML_ARIA_ATTRIBUTE_NAMES:
                continue

            if ignored is None:
                ignored = (
                    overlaps_ignored_block(config, html, token)
                    or inside_ignored_rule(config, html, token, rule["name"])
                    or inside_ignored_linter_block(config, html, token)
                )
            if ignored:
                break

            errors.append({
                "code": rule["name"],
                "line": get_line(attribute.start, line_ends),
                "end": get_line(attribute.name_end, line_ends),
                "match": attribute.name[:20],
                "message": rule["message"],
            })

    return tuple(errors)
