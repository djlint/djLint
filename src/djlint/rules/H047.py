"""Rule H047: Check for aria-hidden on a focusable element.

Hiding an element from assistive technology while leaving it in the tab
order strands a keyboard user on a control their screen reader will not
announce. Only the element's own focusability is judged, which is the part
a template says for certain.
"""

from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING

import regex as re

from djlint.const import TEMPLATE_COMMENT, TEMPLATE_TAG_WHOLE
from djlint.formatter.tokenizer import tokenize_attributes
from djlint.helpers import (
    canonical_template_tag,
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
# The attributes that decide whether an element is reported, and those that do
# so only on some elements.
_JUDGED: Final = frozenset(("aria-hidden", "contenteditable", "hidden", "inert", "tabindex"))
_JUDGED_ON: Final = MappingProxyType({
    "controls": _FOCUSABLE_WITH_CONTROLS,
    "disabled": _DISABLEABLE,
    "href": _FOCUSABLE_WITH_HREF,
    "type": frozenset(("input",)),
})
_TEMPLATE_TAG_PATTERN: Final = compile_pattern(rf"{TEMPLATE_TAG_WHOLE}|\{{", re.S)
# A comment gives up at the next opening tag, so a run of unclosed ones is read
# once. Any other tag is read whole, so what looks like a comment in it is none.
_COMMENT_PATTERN: Final = compile_pattern(
    r"\{%[-+]?\s*comment\b(?:(?!\{%[-+]?\s*comment\b).)*?\{%[-+]?\s*endcomment\s*[-+]?%\}"
    rf"|{TEMPLATE_COMMENT}|(?<!\{{)\{{\#(?:(?!\#\}}|\{{\#).)*+\#\}}|(?P<other>{TEMPLATE_TAG_WHOLE})",
    re.S,
)
# With one of these a comment also removes the spaces around it.
_TRIMMING_COMMENT_PATTERN: Final = compile_pattern(
    r"\{(?:[%\#]-|\{[-~]).*|.*(?:-[%\#]|\*/\s*-\}|~\})\}", re.S
)
# A template that extends this one may write anything in it.
_OVERRIDABLE_BLOCK_PATTERN: Final = compile_pattern(r"\{[{%][-+]?\s*block\b")
_INTEGER_PATTERN: Final = compile_pattern(r"[+-]?[0-9]+")


def _without_comment(match: re.Match[str]) -> str:
    tag = match.group()
    return tag if match["other"] or _TRIMMING_COMMENT_PATTERN.fullmatch(tag) else ""


def _block_change(config: Config, tag: str) -> int | None:
    """How many template blocks a tag opens, -1 when it closes one.

    None when it is no part of a block, and so may write anything.
    """
    canonical = canonical_template_tag(tag)
    if config.tag_unindent_line_ix_pattern.match(canonical):
        return 0
    if config.template_unindent_ix_pattern.match(canonical):
        return -1
    if config.template_indent_ix_pattern.match(canonical):
        return 1
    return None


def _open_blocks(config: Config, text: str, blocks: int) -> int | None:
    """How many template blocks are open after the text between two attributes.

    None when a tag in it may write attributes itself.
    """
    if "{" not in text:
        return blocks
    for tag in _TEMPLATE_TAG_PATTERN.finditer(text):
        change = _block_change(config, tag.group())
        if change is None or _OVERRIDABLE_BLOCK_PATTERN.match(tag.group()):
            return None
        blocks += change
    return blocks


def _open_blocks_after_attribute(config: Config, text: str, blocks: int) -> int | None:
    """How many template blocks are open after an attribute, given what is not in quotes.

    None when it reaches into another branch or out of the block it is in, as
    `class=a{% else %}disabled{% endif %}` does: what follows may be an attribute.
    """
    if "{" not in text:
        return blocks
    opened = 0
    end = 0
    for tag in _TEMPLATE_TAG_PATTERN.finditer(text):
        if opened < 0 and tag.start() != end:
            return None
        end = tag.end()
        change = _block_change(config, tag.group())
        if change is None:
            continue
        if change == 0 and opened <= 0 and blocks:
            return None
        opened += change
    if opened < 0 and end != len(text):
        return None
    return blocks + opened


def _attributes(config: Config, html: str, token: TagToken) -> dict[str, str] | None:
    """The attributes that decide it, by lowercased name, with their values.

    None when a template tag decides which attributes there are, as
    `{{ attrs }}` and `{% if a %}disabled{% endif %}` do. A block that writes only
    attributes that do not decide it, such as a class, changes nothing.
    """
    element = token.name.lower()
    judged = _JUDGED.union(name for name, elements in _JUDGED_ON.items() if element in elements)
    # A comment writes nothing, so what it splits is one.
    area = _COMMENT_PATTERN.sub(_without_comment, html[token.name_end : token.attributes_end])
    found: dict[str, str] = {}
    name = ""
    blocks = 0
    previous_end = 0
    for attribute in tokenize_attributes(area, 0, len(area)):
        blocks_before = _open_blocks(config, area[previous_end : attribute.start], blocks)
        if blocks_before is None:
            return None
        previous_end = attribute.end
        quoted = attribute.value_end is not None and attribute.value_end != attribute.end
        blocks_after = _open_blocks_after_attribute(
            config,
            area[attribute.start : attribute.name_end if quoted else attribute.end],
            blocks_before,
        )
        if blocks_after is None:
            return None
        blocks = blocks_after
        # A value apart from its name, as in `class{% if a %}="b"{% endif %}`, has none.
        if not attribute.name:
            if name in judged:
                return None
            continue
        name = attribute.name.lower()
        # A name such as `data-{{ key }}` can only be one that starts the same, and
        # so can `data{% if a %} class="b"{% else %}-c{% endif %}`.
        written, template, _ = name.partition("{")
        if template or (attribute.value_start is None and area.startswith("{", attribute.end)):
            if any(other.startswith(written.removesuffix("$")) for other in judged):
                return None
            continue
        # Of an attribute written twice, the browser keeps the first.
        if name in found or name not in judged:
            continue
        if blocks_before:
            return None
        found[name] = (
            ""
            if attribute.value_start is None
            else area[attribute.value_start : attribute.value_end].strip()
        )
    if _open_blocks(config, area[previous_end:], blocks) != 0:
        return None
    return found


def _is_focusable(name: str, attributes: dict[str, str]) -> bool:
    """Whether the element takes focus by itself.

    Some elements cannot take focus whatever tabindex they carry: a
    disabled form control, a hidden input and anything `hidden` or
    `inert`. An input whose type is written by a template tag could be
    hidden, so it is not judged.

    For the rest, a tabindex decides the question outright when it is a
    plain number. One written by a template tag could be negative, so the
    element is not judged.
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
    if "{" in tabindex:
        return False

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
        if attributes is None or attributes.get("aria-hidden", "").lower() != "true":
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
