"""Rule T002: Check quote style in Django template tags."""

from __future__ import annotations

from typing import TYPE_CHECKING

import regex as re

from djlint.const import TEMPLATE_TAGS_WITH_QUOTED_ARGUMENTS
from djlint.helpers import (
    inside_html_attribute,
    inside_ignored_linter_block,
    inside_ignored_rule,
    overlaps_ignored_block,
)
from djlint.lint import get_line
from djlint.patterns import compile_pattern

if TYPE_CHECKING:
    from typing import Any, Final

    from djlint.settings import Config
    from djlint.types import LintError


SINGLE_QUOTE_MESSAGE: Final = "Single quotes should be used in tags."

# A tag left open ends at the next opener, as the formatter reads it, so a run
# of unclosed ones is read once rather than each to the end of the file.
_QUOTED_TAG_TEMPLATE: Final = (
    rf"{{%[-+]?[ \t]*?(?:{TEMPLATE_TAGS_WITH_QUOTED_ARGUMENTS})[\s]+?"
    r"(?:(?:(?!%}|{%|QUOTE).)+?=)?QUOTE(?:(?!%}|{%|QUOTE|WANTED).)*?QUOTE"
    r"(?:(?!%}|{%).)*?%}"
)
_WRONGLY_QUOTED_TAG_PATTERNS: Final = {
    style: compile_pattern(
        _QUOTED_TAG_TEMPLATE.replace("QUOTE", quote).replace("WANTED", wanted), re.S
    )
    for style, quote, wanted in (("double", "'", '"'), ("single", '"', "'"))
}


def run(
    rule: dict[str, Any],
    config: Config,
    html: str,
    filepath: str,
    line_ends: list[dict[str, int]],
    *args: Any,
    **kwargs: Any,
) -> tuple[LintError, ...]:
    """Check for wrongly quoted strings outside HTML attributes.

    A string is reported only when the formatter can rewrite it, so one
    already holding the quote it would be rewritten to is left alone.
    """
    message = SINGLE_QUOTE_MESSAGE if config.quote_style == "single" else rule["message"]
    errors: list[LintError] = []
    for match in _WRONGLY_QUOTED_TAG_PATTERNS[config.quote_style].finditer(html):
        if (
            inside_html_attribute(html, match)
            or overlaps_ignored_block(config, html, match)
            or inside_ignored_rule(config, html, match, rule["name"])
            or inside_ignored_linter_block(config, html, match)
        ):
            continue

        errors.append({
            "code": rule["name"],
            "line": get_line(match.start(), line_ends),
            "end": get_line(match.end(), line_ends),
            "match": match.group().strip()[:20],
            "message": message,
        })
    return tuple(errors)
