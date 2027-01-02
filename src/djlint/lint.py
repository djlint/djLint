"""Djlint html linter."""

from __future__ import annotations

import importlib
import sys
from bisect import bisect_right
from collections.abc import Sequence
from itertools import chain
from operator import itemgetter
from types import MappingProxyType
from typing import TYPE_CHECKING

import regex as re

from djlint.chameleon import (
    closed_element_spans,
    hold_closed_elements,
    is_certain,
    restore_closed_elements,
)
from djlint.formatter.mako import chameleon_expressions
from djlint.formatter.template_strings import hold_text_for_rules, restore_text
from djlint.helpers import (
    blank_highlighted_code,
    inside_html_attribute,
    inside_ignored_linter_block,
    inside_ignored_rule,
    inside_template_block,
    overlaps_ignored_block,
)
from djlint.patterns import compile_pattern

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path
    from typing import Any, Final

    from djlint.settings import Config
    from djlint.types import LintError


flags: Final = MappingProxyType({
    "re.A": re.A,
    "re.ASCII": re.ASCII,
    "re.I": re.I,
    "re.IGNORECASE": re.IGNORECASE,
    "re.M": re.M,
    "re.MULTILINE": re.MULTILINE,
    "re.S": re.S,
    "re.DOTALL": re.DOTALL,
    "re.X": re.X,
    "re.VERBOSE": re.VERBOSE,
    "re.L": re.L,
    "re.LOCALE": re.LOCALE,
})
_LINE_PATTERN: Final = compile_pattern(r"(?:.*\n)|(?:[^\n]+$)")
_POSITION_PATTERN: Final = compile_pattern(r"\d+:\d+")
_line_end: Final = itemgetter("end")


def build_flags(flag_list: str | int) -> int:
    """Build list of regex flags."""
    if isinstance(flag_list, int):
        return flag_list
    split_flags = flag_list.split("|")
    combined_flags = 0
    for flag in split_flags:
        combined_flags |= flags[flag.strip()]
    return combined_flags


def get_line(start: int, line_ends: Sequence[Mapping[str, int]]) -> str:
    """Get the line number and index of match."""
    if not line_ends:
        return f"1:{start}"
    index = min(bisect_right(line_ends, start, key=_line_end), len(line_ends) - 1)
    line = line_ends[index]

    return f"{index + 1}:{start - line['start']}"


def _is_position(position: object) -> bool:
    """Whether a value reads as the `line:column` of a finding."""
    return isinstance(position, str) and bool(_POSITION_PATTERN.fullmatch(position))


def _as_tuple(position: str) -> tuple[int, int]:
    line, column = position.split(":")
    return int(line), int(column)


def _offset(position: str, line_ends: Sequence[Mapping[str, int]]) -> int | None:
    """Where a position is in the text, if its line exists."""
    line, column = _as_tuple(position)
    if not 1 <= line <= len(line_ends):
        return None
    return line_ends[line - 1]["start"] + column


def _end_of_match(error: LintError, line_ends: Sequence[Mapping[str, int]]) -> str:
    """Where the text of a finding ends, for a rule that doesn't say."""
    start = _offset(error["line"], line_ends)
    if start is None:
        return error["line"]
    return get_line(start + len(error["match"]), line_ends)


def _without_trailing_space(
    html: str, error: LintError, line_ends: Sequence[Mapping[str, int]]
) -> LintError:
    """End a finding at its last visible character."""
    start = _offset(error["line"], line_ends)
    end = _offset(error["end"], line_ends)
    if start is None or end is None or end <= start:
        return error
    trimmed = len(html[start:end].rstrip())
    if not trimmed:
        return error
    return {**error, "end": get_line(start + trimmed, line_ends)}


def _module_error(
    rule: Mapping[str, Any], error: LintError, line_ends: Sequence[Mapping[str, int]]
) -> LintError:
    """Give a rule module's finding an end, once its positions are valid."""
    # Whatever a rule returned, which compiled code would reject as it reads it.
    found: Mapping[str, object] = error
    for key in ("code", "match", "message"):
        if not isinstance(found.get(key), str):
            msg = (
                f"Error: {rule['name']} python_module run() returned {key}"
                f" {found.get(key)!r}. It should be a string."
            )
            raise AssertionError(msg)  # noqa: TRY004
    positions = {"line": found.get("line"), "end": found.get("end", "1:0")}
    for key, position in positions.items():
        if not _is_position(position):
            msg = (
                f"Error: {rule['name']} python_module run() returned {key}"
                f" {position!r}. It should be a string of a line and a column,"
                " such as '2:3'."
            )
            raise AssertionError(msg)
    end = error.get("end") or _end_of_match(error, line_ends)
    if _as_tuple(end) < _as_tuple(error["line"]):
        msg = (
            f"Error: {rule['name']} python_module run() returned end {end!r},"
            f" which is before line {error['line']!r}."
        )
        raise AssertionError(msg)
    return {**error, "end": end}


def _import_rule_module(config: Config, name: str) -> Any:
    """Import a rule's module, which can be in the project.

    The project goes last on the path, so that its html.py doesn't stand in
    for the standard library's, and it stays there for what a rule imports
    while it runs. Only a custom rule puts it there: without one, nothing of
    the project can be imported.
    """
    root = str(config.project_root)
    if not name.startswith("djlint.") and root not in sys.path:
        sys.path.append(root)
    return importlib.import_module(name)


def _is_html_inside_template_tag(config: Config, html: str, match: re.Match[str]) -> bool:
    """Whether the match is markup written inside a template tag.

    Html-like content in a template tag, such as a string argument, is not
    part of the document. Rules that target template syntax itself match
    starting at the tag delimiters, so they still apply.
    """
    return not match.group().startswith(("{%", "{{")) and inside_template_block(config, html, match)


def _is_reported(config: Config, html: str, match: re.Match[str], rule: Mapping[str, Any]) -> bool:
    """Whether a pattern match is a finding rather than ignored content.

    A rule looking for a tag sets `skip_in_attributes`, because markup
    written inside an attribute value, as in `<p title="a<br>b">`, is text
    rather than a tag of its own.
    """
    if rule.get("skip_in_attributes") and inside_html_attribute(html, match):
        return False
    return (
        not overlaps_ignored_block(config, html, match)
        and not _is_html_inside_template_tag(config, html, match)
        and not inside_ignored_rule(config, html, match, rule["name"])
        and not inside_ignored_linter_block(config, html, match)
    )


def linter(config: Config, html: str, filename: str, filepath: str) -> dict[str, list[LintError]]:
    """Lint a html string.

    A byte order mark is not markup, so no rule sees it and columns are
    counted from the character after it, as editors count them.

    What the strings of template tags hold is kept from the rules of djLint, and
    from the ones about markup also the quotes of a tag nested in an attribute;
    those about template tags have to see them. A project's own rules see the
    file as it is written.
    """
    # As reading a file does, or a line that ends in `\r` is not one to the rules.
    html = html.removeprefix("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    shown = html
    # An expression of Chameleon writes text, so a tag in it is none.
    expressions: list[tuple[int, int]] = []
    if config.profile == "liquid":
        shown = blank_highlighted_code(html)
    elif config.profile == "chameleon":
        shown = hold_closed_elements(html)
        expressions = chameleon_expressions(html)
    html_for_tags, html_for_markup = hold_text_for_rules(shown, expressions)
    html_with_names = html_for_markup
    closed_elements: list[tuple[int, int]] = []
    if config.profile == "chameleon":
        closed_elements = closed_element_spans(html_for_markup)
        html_with_names = restore_closed_elements(html_for_markup)
    file_errors: list[LintError] = []
    line_ends = [{"start": m.start(), "end": m.end()} for m in _LINE_PATTERN.finditer(html)]

    ignored_rules: set[str] = set()

    for pattern, rules in config.per_file_ignores.items():
        if compile_pattern(pattern, re.X).search(filepath):
            ignored_rules.update(x.strip() for x in rules.split(","))

    for rule in config.linter_rules:
        rule = rule["rule"]  # noqa: PLW2901

        if rule["name"] in ignored_rules:
            continue

        if not rule.get("bundled"):
            source = html
        elif rule["name"].startswith("T"):
            source = html_for_tags
        else:
            source = html_for_markup
        rule_errors: list[LintError] = []

        if "python_module" in rule:
            rule_module = _import_rule_module(config, rule["python_module"])
            module_errors = rule_module.run(
                rule=rule, config=config, html=source, filepath=filepath, line_ends=line_ends
            )
            if not isinstance(module_errors, Sequence):
                msg = (
                    f"Error: {rule['name']} python_module run() should return"
                    " a sequence of dict with keys: code, line, match, message."
                )
                raise AssertionError(msg)
            rule_errors.extend(_module_error(rule, error, line_ends) for error in module_errors)

        else:
            for pattern in rule["compiled_patterns"]:
                matches = pattern.finditer(source)
                if closed_elements and source is html_for_markup:
                    # A pattern that names an element does not know its stand-in.
                    named = (
                        pattern.match(html_with_names, start, end) for start, end in closed_elements
                    )
                    matches = chain(matches, filter(None, named))
                rule_errors.extend(
                    {
                        "code": rule["name"],
                        "line": get_line(match.start(), line_ends),
                        "end": get_line(match.end(), line_ends),
                        "match": match.group().strip()[:20],
                        "message": rule["message"],
                    }
                    for match in matches
                    if _is_reported(config, source, match, rule)
                )

        if rule.get("bundled") and config.profile == "chameleon":
            rule_errors = [
                error
                for error in rule_errors
                if (start := _offset(error["line"], line_ends)) is None
                or is_certain(source, error["code"], start)
            ]
        if source is not html:
            for error in rule_errors:
                # What is not held is the template's own.
                match = error["match"] if source is shown else restore_text(error["match"])
                error["match"] = restore_closed_elements(match)
        file_errors.extend(rule_errors)

    seen: set[tuple[str, ...]] = set()
    unique_errors = []
    for error in file_errors:
        key = (error["code"], error["line"], error["match"], error["message"])
        if key not in seen:
            seen.add(key)
            unique_errors.append(_without_trailing_space(html, error, line_ends))
    return {filename: unique_errors}


def lint_file(config: Config, this_file: Path) -> dict[str, list[LintError]]:
    """Check file for formatting errors."""
    filename = str(this_file)

    html = this_file.read_text(encoding="utf-8")

    return linter(config, html, filename, this_file.as_posix())
