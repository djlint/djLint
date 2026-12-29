"""Rule H047: Check for aria-hidden on a focusable element.

Hiding an element from assistive technology while leaving it in the tab
order strands a keyboard user on a control their screen reader will not
announce. Only the element's own focusability is judged, which is the part
a template says for certain.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import regex as re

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

_ALWAYS_FOCUSABLE: Final = frozenset(("button", "iframe", "input", "select", "summary", "textarea"))
_FOCUSABLE_WITH_HREF: Final = frozenset(("a", "area"))
_FOCUSABLE_WITH_CONTROLS: Final = frozenset(("audio", "video"))
# On any other element `disabled` does not stop it taking focus, a
# `<fieldset>` with a tabindex included.
_DISABLEABLE: Final = frozenset(("button", "input", "option", "optgroup", "select", "textarea"))
# Any other value, such as "inherit", leaves the element as it is.
_EDITABLE: Final = frozenset(("", "plaintext-only", "true"))
_ARIA_HIDDEN_PATTERN: Final = compile_pattern(r"(?<![-.:\w])aria-hidden\s*=", re.I)
_INTEGER_PATTERN: Final = compile_pattern(r"[+-]?[0-9]+")


def _attributes(config: Config, html: str, token: TagToken) -> dict[str, str]:
    """The tag's attribute names, lowercased, with their unquoted values."""
    group = html[token.name_end : token.attributes_end]
    found: dict[str, str] = {}
    for match in config.attribute_pattern.finditer(group):
        name, value = match.group(1, 2)
        if not name:
            continue
        # Of an attribute written twice, the browser keeps the first.
        found.setdefault(name.lower(), (value or "").strip("\"'").strip())
    return found


def _is_focusable(name: str, attributes: dict[str, str]) -> bool:
    """Whether the element takes focus by itself.

    Some elements cannot take focus whatever tabindex they carry: a
    disabled form control, a hidden input and anything `hidden` or
    `inert`. An input whose type is written by a template tag could be
    hidden, so it is not judged.

    For the rest, a tabindex decides the question outright when it is a
    plain number. One written by a template tag says nothing either way,
    so the element is judged on what it is instead.
    """
    if name in _DISABLEABLE and "disabled" in attributes:
        return False
    # An element hidden until found is still rendered and takes focus.
    if "inert" in attributes or attributes.get("hidden", "until-found").lower() != "until-found":
        return False
    if name == "input":
        input_type = attributes.get("type", "").lower()
        if input_type == "hidden" or "{" in input_type:
            return False

    tabindex = attributes.get("tabindex", "")
    if _INTEGER_PATTERN.fullmatch(tabindex):
        # The sign is read from the digits: int() refuses a value longer
        # than Python's conversion limit, and "-0" is zero.
        return not (tabindex.startswith("-") and tabindex.strip("-0"))

    if name in _ALWAYS_FOCUSABLE:
        return True
    if name in _FOCUSABLE_WITH_HREF:
        return "href" in attributes
    if name in _FOCUSABLE_WITH_CONTROLS:
        return "controls" in attributes
    return attributes.get("contenteditable", "false").lower() in _EDITABLE


def run(
    rule: dict[str, Any],
    config: Config,
    html: str,
    filepath: str,
    line_ends: list[dict[str, int]],
    *args: Any,
    **kwargs: Any,
) -> tuple[LintError, ...]:
    """Check for aria-hidden on a focusable element."""
    errors: list[LintError] = []

    for token in tokenize_markup(html):
        if token.closing or token.declaration:
            continue

        if not _ARIA_HIDDEN_PATTERN.search(html, token.name_end, token.attributes_end):
            continue

        attributes = _attributes(config, html, token)
        if attributes.get("aria-hidden", "").lower() != "true":
            continue

        if not _is_focusable(token.name.lower(), attributes):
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
