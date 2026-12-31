"""Rule T038: Check that template block tags have matching end tags."""

from __future__ import annotations

from typing import TYPE_CHECKING

import regex as re

from djlint.const import TEMPLATE_COMMENT, TEMPLATE_EXPRESSION
from djlint.helpers import inside_ignored_linter_block, inside_ignored_rule, overlaps_ignored_block
from djlint.lint import get_line
from djlint.patterns import compile_pattern

if TYPE_CHECKING:
    from typing import Any, Final

    from djlint.settings import Config
    from djlint.types import LintError


ORPHAN_END_MESSAGE: Final = "End tag has no matching block tag."
MISMATCH_MESSAGE: Final = "Endblock name should match opening block name."

_HANDLEBARS_RAW_BLOCK: Final = (
    r"\{\{\{\{#?\s*([\w.-]+)(?:(?!\}\}\}\}).)*\}\}\}\}(?:(?!\{\{\{\{/).)*?\{\{\{\{/\s*\1\s*\}\}\}\}"
)
# A second opener means the first tag never closed, as no template
# language nests them, so a run of unclosed tags is read once. A string is
# stepped over whole, so an opener written inside one, as in
# `{% with a="{%" %}`, is text; a string left open is read as plain text.
_STATEMENT: Final = r"\{%(?>\"(?:(?!%\})[^\"])*\"|'(?:(?!%\})[^'])*'|(?!%\}|\{%).)*%\}"

_TEMPLATE_TAG_PATTERN: Final = compile_pattern(
    f"{_HANDLEBARS_RAW_BLOCK}|{TEMPLATE_COMMENT}|{TEMPLATE_EXPRESSION}|{_STATEMENT}", re.S
)
_HANDLEBARS_BLOCK_OPEN_PATTERN: Final = compile_pattern(r"\{\{~?[#^]")
_HANDLEBARS_BLOCK_CLOSE_PATTERN: Final = compile_pattern(r"\{\{~?/(?!\*)")
_OPEN_NAME_PATTERN: Final = compile_pattern(r"(?:\{%[-+]?|\{\{~?[#^][*>]?)\s*(#?[\w.-]+)")
_END_NAME_PATTERN: Final = compile_pattern(
    r"\{%[-+]?\s*(?:end([\w.-]*)|/([\w.-]+))|\{\{~?/\s*([\w.-]+)"
)
_BLOCK_LABEL_PATTERN: Final = compile_pattern(
    r"\{%[-+]?\s*(?:end)?block\s+([^\s%+-](?:[^\s%]*[^\s%+-])?)"
)


def _ignored(rule: dict[str, Any], config: Config, html: str, match: re.Match[str]) -> bool:
    return (
        overlaps_ignored_block(config, html, match)
        or inside_ignored_rule(config, html, match, rule["name"])
        or inside_ignored_linter_block(config, html, match)
    )


def _error(
    rule: dict[str, Any], match: re.Match[str], line_ends: list[dict[str, int]], message: str
) -> LintError:
    return {
        "code": rule["name"],
        "line": get_line(match.start(), line_ends),
        "end": get_line(match.end(), line_ends),
        "match": match.group().strip()[:20],
        "message": message,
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
    """Check that template block tags have matching end tags.

    Handlebars raw blocks, comments and expressions are matched whole, so
    the tags nested inside them are never scanned as real tags and nothing
    in them needs pairing.

    An end tag whose name was opened earlier by a tag djLint does not
    model, as a project's own `{% mytag %}...{% endmytag %}`, is left
    alone: the closer is recognised generically while the opener is not,
    so reporting it would call every custom block an orphan.
    """
    errors: list[LintError] = []
    open_tags: list[tuple[str, re.Match[str]]] = []
    opened_names: set[str] = set()

    for match in _TEMPLATE_TAG_PATTERN.finditer(html):
        tag = match.group()

        opens_handlebars_block = _HANDLEBARS_BLOCK_OPEN_PATTERN.match(tag)
        if (
            tag.startswith("{{")
            and not opens_handlebars_block
            and not _HANDLEBARS_BLOCK_CLOSE_PATTERN.match(tag)
        ):
            continue

        if config.template_end_ix_pattern.match(tag):
            end_name = _END_NAME_PATTERN.match(tag)
            if end_name is None:
                continue
            if _ignored(rule, config, html, match):
                continue
            # `{% #card %}` ends with `{% /card %}`.
            component = end_name.group(2)
            name = f"#{component}" if component else end_name.group(1) or end_name.group(3)
            if not name:
                if open_tags:
                    open_tags.pop()
                else:
                    errors.append(_error(rule, match, line_ends, ORPHAN_END_MESSAGE))
                continue
            for index in range(len(open_tags) - 1, -1, -1):
                if open_tags[index][0] == name:
                    never_closed = open_tags[index + 1 :]
                    errors.extend(
                        _error(rule, open_match, line_ends, rule["message"])
                        for _, open_match in never_closed
                    )
                    # Reported once, an end tag of theirs that follows is no orphan.
                    opened_names.update(never_closed_name for never_closed_name, _ in never_closed)
                    open_match = open_tags[index][1]
                    del open_tags[index:]
                    if name == "block":
                        close_label = _BLOCK_LABEL_PATTERN.match(tag)
                        open_label = _BLOCK_LABEL_PATTERN.match(open_match.group())
                        if (
                            close_label
                            and open_label
                            and close_label.group(1) != open_label.group(1)
                        ):
                            errors.append(_error(rule, match, line_ends, MISMATCH_MESSAGE))
                    break
            else:
                if name not in opened_names:
                    errors.append(_error(rule, match, line_ends, ORPHAN_END_MESSAGE))

        elif config.template_indent_ix_pattern.match(tag) or opens_handlebars_block:
            open_name = _OPEN_NAME_PATTERN.match(tag)
            if open_name is None or _ignored(rule, config, html, match):
                continue
            open_tags.append((open_name.group(1), match))

        else:
            open_name = _OPEN_NAME_PATTERN.match(tag)
            if open_name is not None:
                opened_names.add(open_name.group(1))

    errors.extend(
        _error(rule, open_match, line_ends, rule["message"]) for _, open_match in open_tags
    )
    return tuple(errors)
