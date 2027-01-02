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

    It ends after the closing quote of its value, or after its name when it has
    no value. The value is as written, without its quotes.
    """

    start: int
    end: int
    name_end: int
    value_start: int | None
    value_end: int | None
    name: str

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
_TEMPLATE_COMMENT: Final = compile_pattern(r"\{\#|\{\{[-~]?\s*(?:/\*|!)")
# The blocks that can have branches, and the tags that start a branch.
_BRANCHING_BLOCK_TAG: Final = compile_pattern(
    r"""\{%[-+]?\s*(?:if\w*|unless|for|case|switch|with)\b
    |\{\{[-~]?\s*(?:[\#^](?!\s*[-~]?\}\})|(?:if|range|with)[\s(])""",
    re.X,
)
_BRANCH_TAG: Final = compile_pattern(
    r"""\{%[-+]?\s*(?:else|elif|elsif|elseif|empty|when)\b
    |\{\{[-~]?\s*(?:else\b|\^\s*[-~]?\}\})""",
    re.X,
)
_NAME_STOPS: Final = "=/\"'<>{}"
# A block of php, python or the like. Mako's `<%def>` and `<%block>` are tags.
_CODE_OPENING: Final = compile_pattern(r"<(?:(?P<php>\?(?:php|python))\b|%(?!\w))", re.I)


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


def _after_mako_expression(source: str, start: int, unclosed: set[int]) -> int | None:
    """Return the end of a balanced Mako expression.

    One that never closes is read to the end of the source, and so would
    be each one that opens inside it, again from each. The first read
    settles those too: one that opens inside at some depth closes only
    where the depth falls back to it, so the ones where it never does are
    remembered in unclosed.
    """
    if start in unclosed:
        return None
    depth = 1
    quote: str | None = None
    cursor = start + 2
    length = len(source)
    # Each expression opening inside: where, at what depth, and after how
    # many closing braces. Then the depth each closing brace leaves.
    inner: list[tuple[int, int, int]] = []
    depths: list[int] = []
    while cursor < length:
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
    lowest = [length] * (len(depths) + 1)
    for index in range(len(depths) - 1, -1, -1):
        lowest[index] = min(depths[index], lowest[index + 1])
    unclosed.update(opener for opener, at, seen in inner if lowest[seen] > at)
    return None


def _after_brace_run_expression(source: str, start: int) -> int | None:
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
        and source[start + open_length : start + open_length + 1] == "{"
    ):
        open_length += 1
    if _starts_markup(source, start + open_length):
        return None
    return _after_delimited(source, start, source[start : start + open_length], "}" * open_length)


def _after_delimited(source: str, start: int, opening: str, closing: str) -> int | None:
    """Return the end of an expression closed by the mirror of opening.

    A second opener before the closing delimiter means the first one was
    never closed: no template language nests these, and reading an
    unclosed `{%` as an expression hides every tag between it and the
    next `%}` anywhere on the page. The closing delimiter is only looked
    for up to that second opener, so a run of unclosed ones is read once.
    """
    after_opening = start + len(opening)
    nested = source.find(opening, after_opening)
    stop = len(source) if nested < 0 else nested + len(closing) - 1
    end = source.find(closing, after_opening, stop)
    return None if end < 0 else end + len(closing)


def _starts_markup(source: str, index: int) -> bool:
    """Whether a template expression would open on a tag bracket.

    No template names a tag as its first token, so `{%-` written as prose,
    as in `<code>{%-</code>`, opens nothing. Reading it as an expression
    would hide every tag up to the next closing delimiter on the page.
    """
    return source[index : index + 1] in {"<", ">"}


def _after_template(source: str, start: int, unclosed: set[int]) -> int | None:
    if source.startswith("${", start):
        return _after_mako_expression(source, start, unclosed)

    if source.startswith("{{", start):
        return _after_brace_run_expression(source, start)

    closing = _TEMPLATE_DELIMITERS.get(source[start : start + 2])
    if not closing:
        return None
    if closing == "%}" and _starts_markup(
        source, start + 3 if source[start + 2 : start + 3] in {"-", "+"} else start + 2
    ):
        return None
    return _after_delimited(source, start, source[start : start + 2], closing)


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
    the tag's. What is in a code block, as in `<?php $a = "<p>"; ?>`, is no tag.
    """
    has_templates = "{" in source
    unclosed: set[int] = set()
    missing_code_ends: set[str] = set()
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

        if marker in {"?", "%"} and (code := _CODE_OPENING.match(source, start)):
            closer = "?>" if code["php"] else "%>"
            if closer not in missing_code_ends:
                code_end = source.find(closer, code.end())
                if code_end >= 0:
                    search_from = code_end + 2
                    continue
                missing_code_ends.add(closer)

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
            elif char in "{}" and quote is None and bare_start < 0:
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


def _writes_nothing(source: str, start: int) -> bool:
    """Whether the template tag at `start` is a statement or a comment."""
    return source[start + 1] in "%#" or any(
        pattern.match(source, start) for pattern in (_TEMPLATE_COMMENT, _BLOCK_TAG, _BRANCH_TAG)
    )


def _after_unquoted(source: str, start: int, stops: str, unclosed: set[int]) -> int:
    """Return the end of an attribute name or of a value without quotes.

    A template tag in it is part of it, except one that belongs to what is
    around it: a comment after it, the end or the next branch of a block that opened before, as in
    `{% if a %}b=c{% endif %}`, and the start of one that goes on after it, as in
    `b=c{% if a %} d{% endif %}`.
    """
    opened: list[str] = []
    # How many blocks were open with the first one that can have branches.
    branching = 0
    cursor = start
    while cursor < len(source):
        char = source[cursor]
        if char in "{$" and (template_end := _after_template(source, cursor, unclosed)) is not None:
            after = source[template_end : template_end + 1]
            ends = after.isspace() or (after != "{" and after in stops)
            if _TEMPLATE_COMMENT.match(source, cursor):
                if ends:
                    break
                cursor = template_end
                continue
            if _BRANCH_TAG.match(source, cursor):
                if not branching:
                    break
                cursor = template_end
                continue
            branches = _BRANCHING_BLOCK_TAG.match(source, cursor) is not None
            if branches and ends and cursor > start:
                break
            if _ends_an_outer_block(source, cursor, opened):
                break
            if len(opened) < branching:
                branching = 0
            elif branches and not branching:
                branching = len(opened)
            cursor = template_end
        elif char.isspace() or char in stops:
            break
        else:
            cursor += 1
    return cursor


def _after_space_and_comments(source: str, start: int, unclosed: set[int]) -> int:
    cursor = start
    while cursor < len(source):
        if source[cursor].isspace():
            cursor += 1
            continue
        if _TEMPLATE_COMMENT.match(source, cursor) is None:
            break
        comment_end = _after_template(source, cursor, unclosed)
        if comment_end is None:
            break
        cursor = comment_end
    return cursor


def _closing_quote(source: str, start: int, quote: str, unclosed: set[int]) -> int:
    """Return where the value that starts here ends, or -1 if nothing closes it.

    Each search for the quote stops at a template tag, and starts again only
    after a tag that goes past the quote found.
    """
    quote_end = -1
    cursor = start
    while True:
        if quote_end < cursor:
            quote_end = source.find(quote, cursor)
            if quote_end < 0:
                return -1
        opener = _next_template_opener(source, cursor, quote_end)
        if opener < 0:
            return quote_end
        cursor = _after_template(source, opener, unclosed) or opener + 1


def tokenize_attributes(source: str, start: int, end: int) -> Iterator[AttributeToken]:
    """Yield the attributes in source[start:end], such as the inside of a tag.

    An attribute that a condition writes is one like any other, and one in each
    of its branches is yielded for each. A template expression that stands
    alone, as `{{ attrs }}`, may write anything, so it is none. A value apart from
    its name, as in `alt{% if a %}="b"{% endif %}`, comes after it with no name. A template tag in
    a value is read whole, so a quote in it does not end the value.
    """
    # What is after the end must not close a template tag left open before it.
    area = source[start:end]
    unclosed: set[int] = set()
    cursor = 0
    while cursor < len(area):
        if (
            area[cursor] == "{"
            and (template_end := _after_template(area, cursor, unclosed)) is not None
            and _writes_nothing(area, cursor)
        ):
            cursor = template_end
            continue
        name_start = cursor
        name_end = _after_unquoted(area, name_start, _NAME_STOPS, unclosed)
        if name_end == name_start and area[cursor] != "=":
            cursor += 1
            continue

        value_start: int | None = None
        value_end: int | None = None
        cursor = name_end
        equals = _after_space_and_comments(area, name_end, unclosed)
        if area.startswith("=", equals):
            value_start = _after_space_and_comments(area, equals + 1, unclosed)
            if area.startswith(('"', "'"), value_start):
                value_start += 1
                value_end = _closing_quote(area, value_start, area[value_start - 1], unclosed)
                if value_end < 0:
                    return
                cursor = value_end + 1
            else:
                cursor = value_end = _after_unquoted(area, value_start, ">", unclosed)
        elif area[name_start] in "{$" and area[name_end - 1] == "}":
            continue
        yield AttributeToken(
            start=start + name_start,
            end=start + cursor,
            name_end=start + name_end,
            value_start=None if value_start is None else start + value_start,
            value_end=None if value_end is None else start + value_end,
            name=area[name_start:name_end],
        )
