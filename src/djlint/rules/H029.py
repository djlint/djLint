"""Rule H029: Check the case of a form's method."""

from __future__ import annotations

from typing import TYPE_CHECKING

from djlint.helpers import (
    inside_html_attribute,
    inside_ignored_linter_block,
    inside_ignored_rule,
    inside_template_block,
    overlaps_ignored_block,
)
from djlint.lint import get_line
from djlint.patterns import compile_pattern

if TYPE_CHECKING:
    from typing import Any, Final

    from djlint.settings import Config
    from djlint.types import LintError


UPPERCASE_MESSAGE: Final = "Consider using uppercase form method values."

# The name must start on a name boundary, so data-method is not method.
_METHOD_TEMPLATE: Final = (
    r"<[fF][oO][rR][mM]\b"
    r"(?:\"[^\"]*\"|'[^']*'|{{(?:[^{}]|{(?!{)[^{}]*}|}(?!}))*}}+"
    r"|{%(?:[^%{]|{(?!%)|%(?!}))*%}|{\#(?:[^\#{]|{(?!\#)|\#(?!}))*\#}"
    r"|{(?![{%\#])[^{}<>]*}|[^'\"<>{}/])*"
    r"(?<![-.:\w])[mM][eE][tT][hH][oO][dD]=([\"'])[a-zA-Z]*?[UNWANTED][a-zA-Z]*?\1"
)
_WRONGLY_CASED_METHOD_PATTERNS: Final = {
    case: compile_pattern(_METHOD_TEMPLATE.replace("UNWANTED", unwanted))
    for case, unwanted in (("lowercase", "A-Z"), ("uppercase", "a-z"))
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
    """Check for a form method in another case than `form_method_case` asks for."""
    uppercase = config.form_method_case == "uppercase"
    return tuple(
        {
            "code": rule["name"],
            "line": get_line(match.start(), line_ends),
            "end": get_line(match.end(), line_ends),
            "match": match.group().strip()[:20],
            "message": UPPERCASE_MESSAGE if uppercase else rule["message"],
        }
        for match in _WRONGLY_CASED_METHOD_PATTERNS[config.form_method_case].finditer(html)
        if not (
            inside_html_attribute(html, match)
            or overlaps_ignored_block(config, html, match)
            or inside_template_block(config, html, match)
            or inside_ignored_rule(config, html, match, rule["name"])
            or inside_ignored_linter_block(config, html, match)
        )
    )
