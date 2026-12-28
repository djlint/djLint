"""Rule H029: Check the case of a form's method."""

from __future__ import annotations

from typing import TYPE_CHECKING

from djlint.formatter.attribute_values import FORM_METHOD_PATTERN, cased_form_method
from djlint.helpers import (
    enclosing_attribute_quote,
    inside_ignored_linter_block,
    inside_ignored_rule,
    inside_template_block,
    overlaps_ignored_block,
)
from djlint.lint import get_line

if TYPE_CHECKING:
    from typing import Any, Final

    from djlint.settings import Config
    from djlint.types import LintError


UPPERCASE_MESSAGE: Final = "Consider using uppercase form method values."


def run(
    rule: dict[str, Any],
    config: Config,
    html: str,
    filepath: str,
    line_ends: list[dict[str, int]],
    *args: Any,
    **kwargs: Any,
) -> tuple[LintError, ...]:
    """Check for the form methods the formatter would write in another case."""
    message = UPPERCASE_MESSAGE if config.form_method_case == "uppercase" else rule["message"]
    return tuple(
        {
            "code": rule["name"],
            "line": get_line(match.start(), line_ends),
            "end": get_line(match.end(), line_ends),
            "match": match.group().strip()[:20],
            "message": message,
        }
        for match in FORM_METHOD_PATTERN.finditer(html)
        if match.group(4) != cased_form_method(match.group(4), config)
        and not (
            enclosing_attribute_quote(html, match.end(1)) is not None
            or overlaps_ignored_block(config, html, match)
            or inside_template_block(config, html, match)
            or inside_ignored_rule(config, html, match, rule["name"])
            or inside_ignored_linter_block(config, html, match)
        )
    )
