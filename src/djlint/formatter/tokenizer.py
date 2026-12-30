"""Lossless HTML tag tokenization."""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING, final

import regex as re

from djlint.patterns import compile_pattern

if TYPE_CHECKING:
    from collections.abc import Iterator
    from typing import Final


@final
@dataclass(repr=False, eq=False, frozen=True, match_args=False, kw_only=True, slots=True)
class TagToken:
    """Source positions for one HTML tag."""

    start: int
    end: int
    name_start: int
    name_end: int
    attributes_end: int
    name: str
    closing: bool
    declaration: bool
    self_closing: bool

    def span(self) -> tuple[int, int]:
        """Return the source span."""
        return self.start, self.end


@final
@dataclass(repr=False, eq=False, frozen=True, match_args=False, kw_only=True, slots=True)
class AttributeToken:
    """Source positions for one HTML attribute.

    `value_start` and `value_end` mark the raw value inside any quotes,
    and both are `None` for a valueless attribute. `start` and `end` span
    the attribute from `name_start` through any closing quote or bare
    value.
    """

    start: int
    end: int
    name_start: int
    name_end: int
    value_start: int | None
    value_end: int | None
    name: str
    quote: str | None

    def span(self) -> tuple[int, int]:
        """Return the source span."""
        return self.start, self.end


_TEMPLATE_DELIMITERS: Final = MappingProxyType({"{%": "%}", "{#": "#}"})
# handlebars raw blocks open with "{{{{", the longest brace run of any
# template language
_LONGEST_BRACE_RUN: Final = 4
# The tags that open or end a block, as in `{% if %}`, `{{#if}}`, `{{^if}}`,
# `{{#> layout}}`, `{{ if }}` and `{{{{raw}}}}`. Any other `{% %}` tag passes for
# one that opens a block.
_BLOCK_TAG: Final = compile_pattern(
    r"""\{%[-+]?+\s*+(?!set\b[^%|]*=)(?P<end>end)?(?P<name>\w*)
    |(?P<raw>\{\{\{\{)\s*(?P<end>/)?(?P<name>[^\s{}]*)
    |\{\{[-~]?\s*(?:
        [\#^]\s*[>*]?\s*(?P<name>[^\s{}~]*)
        |(?P<end>/)(?!\*)\s*(?P<name>[^\s{}~]*)
        |(?P<end>end)\s*-?\}\}
        |(?:if|range|with|block|define)[\s(]
    )""",
    re.S | re.X,
)
_RAW_BLOCKS: Final = frozenset(("{%comment", "{%raw", "{%verbatim"))
_TEMPLATE_COMMENT_START: Final = compile_pattern(r"\{#|\{\{[-~]?\s*(?:/\*|!)")
_BRANCH_TAG: Final = compile_pattern(
    r"""\{%[-+]?\s*(?:else|elif|elsif|elseif|empty|when)\b
    |\{\{[-~]?\s*(?:else(?:\s+if\b|\s*[-~]?\}\})|\^\s*[-~]?\}\})""",
    re.S | re.X,
)
_BLOCK_OPENER_TAG: Final = compile_pattern(
    r"""\{%[-+]?\s*(?:if|for|unless|case|with|block|macro|filter|autoescape|spaceless)\b
    |\{\{\{\{(?!\s*/)
    |\{\{[-~]?\s*(?:[\#^](?!\s*[-~]?\}\})|(?:if|range|with|block|define)[\s(])""",
    re.S | re.X,
)
_BRANCHABLE_BLOCKS: Final = frozenset((
    "{%if",
    "{%for",
    "{%unless",
    "{%case",
    "{%with",
    "{{if",
    "{{range",
    "{{with",
))
_NON_VALUE_TEMPLATE: Final = compile_pattern(
    r"""\{[%#]
    |\{\{\{\{
    |\{\{[-~]?\s*(?:
        /\*
        |!
        |[\#^/]
        |else(?:\s+if\b|\s*[-~]?\}\})
        |end\s*[-~]?\}\}
        |(?:if|range|with|block|define)[\s(]
    )""",
    re.S | re.X,
)
_ATTRIBUTE_NAME_STOPS: Final = frozenset("=/\"'<>}\x00")


def _ends_an_outer_block(source: str, start: int, opened: list[str]) -> bool:
    """Whether the template tag at `start` ends a block missing from `opened`.

    `opened` holds the open blocks, each as its delimiter and name, the last
    one innermost, and is updated for the tag.
    """
    tag = _BLOCK_TAG.match(source, start)
    if tag is None:
        return False
    # `{{ end }}` ends any block of a Go template, so those have no name.
    block = (tag["raw"] or source[start : start + 2]) + (tag["name"] or "")
    # The tags in a raw block are text, all but its own end.
    if (
        opened
        and (opened[-1] in _RAW_BLOCKS or opened[-1].startswith("{{{{"))
        and not (tag["end"] and block == opened[-1])
    ):
        return False
    if not tag["end"]:
        opened.append(block)
        return False
    while opened:
        if opened.pop() == block:
            return False
    return True


def _after_mako_expression(source: str, start: int, unclosed: set[int], limit: int) -> int | None:
    """Return the end of a balanced Mako expression.

    One that never closes is read to `limit`, and so would be each one
    that opens inside it, again from each. The first read settles those
    too: one that opens inside at some depth closes only where the depth
    falls back to it, so the ones where it never does are remembered in
    unclosed.
    """
    if start in unclosed:
        return None
    depth = 1
    quote: str | None = None
    cursor = start + 2
    # Each expression opening inside: where, at what depth, and after how
    # many closing braces. Then the depth each closing brace leaves.
    inner: list[tuple[int, int, int]] = []
    depths: list[int] = []
    while cursor < limit:
        char = source[cursor]
        if quote is not None:
            if char == "\\":
                cursor += 2
                continue
            if char == quote:
                quote = None
        elif char in "\"'":
            quote = char
        elif char == "{":
            if source[cursor - 1] == "$":
                inner.append((cursor - 1, depth, len(depths)))
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return cursor + 1
            depths.append(depth)
        cursor += 1

    unclosed.add(start)
    lowest = [limit] * (len(depths) + 1)
    for index in range(len(depths) - 1, -1, -1):
        lowest[index] = min(depths[index], lowest[index + 1])
    unclosed.update(opener for opener, at, seen in inner if lowest[seen] > at)
    return None


def _after_brace_run_expression(source: str, start: int, limit: int) -> int | None:
    """Return the end of a {{ }}, {{{ }}} or {{{{ }}}} expression.

    Handlebars allows a variable-length brace run, so the opening run is
    matched with a closing run of the same length; a leftover brace would
    otherwise abort the surrounding tag scan. Counting past the longest
    run a template language opens with would read a long run of braces
    again from each one of them.
    """
    open_length = 2
    while (
        open_length < _LONGEST_BRACE_RUN
        and start + open_length < limit
        and source[start + open_length] == "{"
    ):
        open_length += 1
    if start + open_length >= limit or _starts_markup(source, start + open_length):
        return None
    return _after_delimited(
        source, start, source[start : start + open_length], "}" * open_length, limit
    )


def _after_delimited(source: str, start: int, opening: str, closing: str, limit: int) -> int | None:
    """Return the end of an expression closed by the mirror of opening.

    A second opener before the closing delimiter means the first one was
    never closed: no template language nests these, and reading an
    unclosed `{%` as an expression hides every tag between it and the
    next `%}` anywhere on the page. The closing delimiter is only looked
    for up to that second opener, so a run of unclosed ones is read once.
    """
    after_opening = start + len(opening)
    nested = source.find(opening, after_opening, limit)
    stop = limit if nested < 0 else min(limit, nested + len(closing) - 1)
    end = source.find(closing, after_opening, stop)
    return None if end < 0 else end + len(closing)


def _starts_markup(source: str, index: int) -> bool:
    """Whether a template expression would open on a tag bracket.

    No template names a tag as its first token, so `{%-` written as prose,
    as in `<code>{%-</code>`, opens nothing. Reading it as an expression
    would hide every tag up to the next closing delimiter on the page.
    """
    return source[index : index + 1] in {"<", ">"}


def _after_template(
    source: str, start: int, unclosed: set[int], limit: int | None = None
) -> int | None:
    end = len(source) if limit is None else limit
    if start + 2 > end:
        return None
    if source.startswith("${", start, end):
        return _after_mako_expression(source, start, unclosed, end)

    if source.startswith("{{", start, end):
        return _after_brace_run_expression(source, start, end)

    closing = _TEMPLATE_DELIMITERS.get(source[start : start + 2])
    if not closing:
        return None
    if closing == "%}" and _starts_markup(
        source, start + 3 if source[start + 2 : start + 3] in {"-", "+"} else start + 2
    ):
        return None
    return _after_delimited(source, start, source[start : start + 2], closing, end)


def _has_bare_gt(source: str, start: int, end: int) -> bool:
    """Whether a ">" in source[start:end] is outside a closed string.

    A string that never closes is not a string: its quote belongs to the
    HTML around the expression, as in a="{{">, where the ">" ends the tag.
    """
    quote: str | None = None
    gt_in_quote = False
    cursor = start
    while cursor < end:
        char = source[cursor]
        if quote is not None:
            if char == "\\":
                cursor += 1
            elif char == quote:
                quote = None
                gt_in_quote = False
            elif char == ">":
                gt_in_quote = True
        elif char in "\"'":
            quote = char
        elif char == ">":
            return True
        cursor += 1
    return gt_in_quote


def _next_template_opener(source: str, start: int, stop: int) -> int:
    """Return the next "{" or "${" position in [start, stop), or -1.

    A "$" opens nothing without its brace, so only braces are searched for:
    looking for "$" as well would read past every one of them to the next
    brace, again from each.
    """
    brace = source.find("{", start, stop)
    return brace - 1 if brace > start and source[brace - 1] == "$" else brace


def _enclosing_template_end(source: str, start: int, lt: int, unclosed: set[int]) -> int | None:
    """End of a template expression opening in [start, lt) that spans lt.

    A "<" used as a less-than operator inside a template expression
    ({{ }}, {% %}, {# #}, ${ }) is not a tag start.
    """
    cursor = start
    while cursor < lt:
        opener = _next_template_opener(source, cursor, lt)
        if opener < 0:
            return None
        after = _after_template(source, opener, unclosed)
        if after is None:
            cursor = opener + 1
        elif after > lt:
            return after
        else:
            cursor = after
    return None


def _opens_a_value(source: str, name_end: int, cursor: int) -> bool:
    """Whether the quote at cursor opens an attribute value.

    Only one written after "=" does, as html reads it: a stray quote, as in
    `<b "="" c="d">`, is part of an attribute name, and one in a bare value,
    as in `a=b'c`, part of the value. Read as an opening quote, the stray one
    paired with the next and left the rest of the document unread.
    """
    back = cursor - 1
    while back > name_end and source[back].isspace():
        back -= 1
    return source[back] == "="


def tokenize_tags(source: str) -> Iterator[TagToken]:
    """Yield tags without normalizing or copying their contents.

    Template expressions are skipped so their contents cannot end the tag,
    including inside a quoted value, where a tag such as
    {% translate "You don't have permission" %} would otherwise be read as
    closing the attribute. One spanning the tag's own ">" is left alone: a
    quoted literal like a="{{" has no closing of its own, so the "}}" a
    plain search settles on lies past the end of the tag. A ">" inside one
    of the expression's own strings, as in "{{ x|default:"a>b" }}", is not
    the tag's.
    """
    has_templates = "{" in source
    unclosed: set[int] = set()
    length = len(source)
    search_from = 0
    while (start := source.find("<", search_from)) >= 0:
        if has_templates:
            enclosing_end = _enclosing_template_end(source, search_from, start, unclosed)
            if enclosing_end is not None:
                search_from = enclosing_end
                continue
        # Comments and CDATA sections are declarations too.
        marker = source[start + 1 : start + 2]
        closing = marker == "/"
        declaration = marker == "!"
        if declaration:
            if source.startswith("<!--", start):
                comment_end = source.find("-->", start + 4)
                if comment_end < 0:
                    search_from = start + 4
                    continue
                search_from = comment_end + 3
                continue
            if source.startswith("<![CDATA[", start):
                cdata_end = source.find("]]>", start + 9)
                if cdata_end < 0:
                    search_from = start + 9
                    continue
                search_from = cdata_end + 3
                continue

        name_start = start + 1
        if closing or declaration:
            name_start += 1
        if name_start >= length:
            search_from = start + 1
            continue

        if source[name_start].isalpha():
            # The first character is a letter, so the name runs past it.
            name_end = name_start + 1
            while name_end < length:
                char = source[name_end]
                if char in "/>{" or char.isspace():
                    break
                name_end += 1
        else:
            # A tag whose name a template writes, as in "<{{ tag }}". The
            # name is not markup, but what follows it up to the ">" is the
            # tag's attribute area like any other.
            named_by_template = (
                _after_template(source, name_start, unclosed)
                if has_templates and source[name_start] in {"{", "$"}
                else None
            )
            if named_by_template is None:
                search_from = start + 1
                continue
            name_end = named_by_template

        quote: str | None = None
        quote_end = -1
        # Where the last unquoted value starts and ends. A "/" at its end is
        # part of it, as html reads it: `<a href=/about/>` is not self closed.
        bare_start = -1
        opened_in_value: list[str] = []
        bare_end = -1
        cursor = name_end
        while cursor < length:
            if quote is not None:
                # Inside a value only its closing quote and a template can
                # change the scan. The quote is searched for again only when
                # a template took the cursor past it, and each search stops
                # at it, so no stretch of the value is read twice. A value
                # that never closes has no ">" left to end its tag.
                if quote_end < cursor:
                    quote_end = source.find(quote, cursor)
                    if quote_end < 0:
                        return
                opener = _next_template_opener(source, cursor, quote_end)
                cursor = quote_end if opener < 0 else opener

            char = source[cursor]
            if char == ">":
                attributes_end = cursor
                while attributes_end > name_end and source[attributes_end - 1].isspace():
                    attributes_end -= 1
                if 0 <= bare_start < cursor:
                    bare_end = cursor
                self_closing = (
                    source[attributes_end - 1 : attributes_end] == "/"
                    and attributes_end != bare_end
                )
                if self_closing:
                    attributes_end -= 1
                    while attributes_end > name_end and source[attributes_end - 1].isspace():
                        attributes_end -= 1
                yield TagToken(
                    start=start,
                    end=cursor + 1,
                    name_start=name_start,
                    name_end=name_end,
                    attributes_end=attributes_end,
                    name=source[name_start:name_end],
                    closing=closing,
                    declaration=declaration,
                    self_closing=self_closing,
                )
                search_from = cursor + 1
                break

            if char in {"$", "{"}:
                template_end = _after_template(source, cursor, unclosed)
                spans_tag_end = (
                    template_end is not None
                    and quote is not None
                    and char != "$"
                    and source.find(">", cursor, template_end) >= 0
                    and _has_bare_gt(source, cursor, template_end)
                )
                if template_end is not None and not spans_tag_end:
                    # The end of a block that opened before the value ends it
                    # too, as in `{% if a %}b=c{% endif %}/>`.
                    if bare_start >= 0 and _ends_an_outer_block(source, cursor, opened_in_value):
                        bare_start = -1
                    cursor = template_end
                    continue

            if char in "\"'":
                if quote is not None:
                    quote = None
                elif _opens_a_value(source, name_end, cursor):
                    quote = char
                    bare_start = -1
            elif char in "{}" and quote is None:
                search_from = start + 1
                break
            elif quote is None:
                if char == "=" and bare_start < 0:
                    bare_start = cursor + 1
                    opened_in_value.clear()
                    while source[bare_start : bare_start + 1].isspace():
                        bare_start += 1
                elif cursor > bare_start >= 0 and char.isspace():
                    bare_start, bare_end = -1, cursor
            cursor += 1
        else:
            return


def _is_name_char(char: str) -> bool:
    """Whether `char` can appear as a plain character in an attribute name."""
    return not char.isspace() and char not in _ATTRIBUTE_NAME_STOPS and char != "{"


def _is_branchable_block(block: str) -> bool:
    """Whether `block` is an opening block that can take an else/branch tag."""
    return block in _BRANCHABLE_BLOCKS or block.startswith(("{{#", "{{^"))


def _skip_space_and_comments(source: str, cursor: int, limit: int, unclosed: set[int]) -> int:
    """Advance past whitespace and inline template comments within `[cursor, limit)`."""
    while cursor < limit:
        if source[cursor].isspace():
            cursor += 1
            continue
        if source[cursor] == "{" and _TEMPLATE_COMMENT_START.match(source, cursor) is not None:
            comment_end = _after_template(source, cursor, unclosed, limit)
            if comment_end is not None:
                cursor = comment_end
                continue
        break
    return cursor


def tokenize_attributes(
    source: str, start: int = 0, end: int | None = None
) -> Iterator[AttributeToken]:
    """Yield attributes in `source[start:end]` with offsets into `source`.

    Template tags and comments between attributes are skipped as opaque
    units, so conditional attributes are yielded with their original
    positions and a template comment or condition expression never leaks
    an attribute name. Inside quoted values, template tags and comments
    are stepped over whole so quotes inside them do not end the value.
    """
    limit = len(source) if end is None else min(end, len(source))
    cursor = max(start, 0)
    if cursor >= limit:
        return

    unclosed: set[int] = set()
    while cursor < limit:
        char = source[cursor]
        if char.isspace() or char in _ATTRIBUTE_NAME_STOPS:
            cursor += 1
            continue

        if char in {"{", "$"}:
            template_end = _after_template(source, cursor, unclosed, limit)
            if template_end is not None:
                if _NON_VALUE_TEMPLATE.match(source, cursor) is not None:
                    cursor = template_end
                    continue
                # A value expression like `{{ attrs }}` stands on its own
                # unless it is glued to name characters or followed by `=`.
                if template_end < limit and _is_name_char(source[template_end]):
                    name_start = cursor
                    cursor = template_end
                else:
                    probe = template_end
                    while probe < limit and source[probe].isspace():
                        probe += 1
                    if probe < limit and source[probe] == "=":
                        name_start = cursor
                        cursor = template_end
                    else:
                        cursor = template_end
                        continue
            elif char == "{":
                cursor += 1
                continue
            else:
                name_start = cursor
                cursor += 1
        else:
            name_start = cursor
            cursor += 1

        while cursor < limit:
            char = source[cursor]
            if char.isspace() or char in _ATTRIBUTE_NAME_STOPS:
                break
            if char in {"{", "$"}:
                template_end = _after_template(source, cursor, unclosed, limit)
                if template_end is not None:
                    if _NON_VALUE_TEMPLATE.match(source, cursor) is not None:
                        break
                    cursor = template_end
                    continue
                if char == "{":
                    break
            cursor += 1
        name_end = cursor

        probe = _skip_space_and_comments(source, cursor, limit, unclosed)
        if probe >= limit or source[probe] != "=":
            yield AttributeToken(
                start=name_start,
                end=name_end,
                name_start=name_start,
                name_end=name_end,
                value_start=None,
                value_end=None,
                name=source[name_start:name_end],
                quote=None,
            )
            cursor = probe
            continue

        equals_end = probe + 1
        cursor = _skip_space_and_comments(source, equals_end, limit, unclosed)
        if cursor >= limit:
            yield AttributeToken(
                start=name_start,
                end=equals_end,
                name_start=name_start,
                name_end=name_end,
                value_start=None,
                value_end=None,
                name=source[name_start:name_end],
                quote=None,
            )
            return

        if source[cursor] in "\"'":
            quote = source[cursor]
            value_start = cursor + 1
            cursor = value_start
            quote_end = -1
            while cursor <= limit:
                if quote_end < cursor:
                    quote_end = source.find(quote, cursor, limit)
                    if quote_end < 0:
                        return
                opener = _next_template_opener(source, cursor, quote_end)
                if opener < 0:
                    cursor = quote_end + 1
                    yield AttributeToken(
                        start=name_start,
                        end=cursor,
                        name_start=name_start,
                        name_end=name_end,
                        value_start=value_start,
                        value_end=quote_end,
                        name=source[name_start:name_end],
                        quote=quote,
                    )
                    break
                template_end = _after_template(source, opener, unclosed, limit)
                cursor = template_end if template_end is not None else opener + 1
            continue

        value_start = cursor
        opened_in_value: list[str] = []
        branchable_depths: list[int] = [0]
        while cursor < limit:
            char = source[cursor]
            if char.isspace() or char == ">":
                break
            if char in {"{", "$"}:
                template_end = _after_template(source, cursor, unclosed, limit)
                if template_end is not None:
                    if _TEMPLATE_COMMENT_START.match(source, cursor) is not None:
                        break
                    if _BRANCH_TAG.match(source, cursor) is not None:
                        if branchable_depths[-1] == 0:
                            break
                        cursor = template_end
                        continue
                    if (
                        cursor > value_start
                        and not opened_in_value
                        and _BLOCK_OPENER_TAG.match(source, cursor) is not None
                        and template_end < limit
                        and source[template_end].isspace()
                    ):
                        break
                    previous_depth = len(opened_in_value)
                    if _ends_an_outer_block(source, cursor, opened_in_value):
                        break
                    new_depth = len(opened_in_value)
                    if new_depth > previous_depth:
                        branchable_depths.append(
                            branchable_depths[-1]
                            + (1 if _is_branchable_block(opened_in_value[-1]) else 0)
                        )
                    elif new_depth < previous_depth:
                        del branchable_depths[new_depth + 1 :]
                    cursor = template_end
                    continue
            cursor += 1

        if cursor == value_start:
            yield AttributeToken(
                start=name_start,
                end=equals_end,
                name_start=name_start,
                name_end=name_end,
                value_start=None,
                value_end=None,
                name=source[name_start:name_end],
                quote=None,
            )
        else:
            yield AttributeToken(
                start=name_start,
                end=cursor,
                name_start=name_start,
                name_end=name_end,
                value_start=value_start,
                value_end=cursor,
                name=source[name_start:name_end],
                quote=None,
            )
