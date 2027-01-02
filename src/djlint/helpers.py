"""Collection of shared djLint functions."""

from __future__ import annotations

import itertools
import sys
from bisect import bisect_left, bisect_right
from dataclasses import dataclass, replace
from functools import lru_cache, partial
from types import MappingProxyType
from typing import TYPE_CHECKING, final

import regex as re

from djlint.const import (
    HELD_ELEMENTS,
    HELD_NAME_LETTER,
    KEPT_CDATA,
    KEPT_TRANS,
    QUOTED_ATTRIBUTE_VALUE,
    TAG_ATTRIBUTES,
    TAG_START,
    TEMPLATE_COMMENT,
    TEMPLATE_EXPRESSION,
    TEMPLATE_EXPRESSION_REST,
    TEMPLATE_TAG_WHOLE,
)
from djlint.formatter.tokenizer import tokenize_tags
from djlint.patterns import compile_pattern

if sys.version_info >= (3, 13):  # pragma: >=3.13 cover
    from typing import NamedTuple
else:  # pragma: <3.13 cover
    from typing_extensions import NamedTuple

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator
    from typing import Final

    from typing_extensions import TypeVar

    from djlint.formatter.tokenizer import TagToken
    from djlint.settings import Config
    from djlint.types import SpanMatch

    T = TypeVar("T")


RE_FLAGS_IS: Final = re.I | re.S
RE_FLAGS_IX: Final = re.I | re.X
RE_FLAGS_MSX: Final = re.M | re.S | re.X
RE_FLAGS_MX: Final = re.M | re.X
RE_FLAGS_IMS: Final = re.I | re.M | re.S
RE_FLAGS_IMX: Final = re.I | re.M | re.X
RE_FLAGS_ISX: Final = re.I | re.S | re.X
RE_FLAGS_IMSX: Final = re.I | re.M | re.S | re.X


_SPAN_CACHE_SIZE: Final = 1
_AFTER_EVERY_SPAN: Final = float("inf")
_LINE_CACHE_SIZE: Final = 2048

YAML_FRONT_MATTER: Final = r"""
    # front matter opens the file and holds the site generator's own data,
    # so a block tag in it means "---" is a yaml document separator instead
    # spaces and tabs at the end of its closing line stay outside, so they are
    # trimmed like on any other line; other whitespace there is content
    \A[ \t\r\n]*---(?:(?!\{%)[\s\S])*?^---(?>[^\S\n]*[^\S\n \t])?(?=[ \t]*$)
"""


# whitespace written between a delimiter and the tag name, which every
# template language allows and the shared patterns spell as a space
_LEADING_SPACE_PATTERN: Final = compile_pattern(r"^(\{[{%#][-+~]?)\s+")


def canonical_template_tag(tag: str) -> str:
    """The tag with the whitespace after its opening delimiter as a space.

    The shared indent patterns write that space literally, while every
    template language takes any whitespace there, so a tag broken over
    lines, or written with a tab, is read as the usual one is.
    """
    match = _LEADING_SPACE_PATTERN.match(tag)
    if match is None or tag[match.end(1) : match.end()] == " ":
        return tag
    return f"{tag[: match.end(1)]} {tag[match.end() :]}"


def split_option_list(value: str | None) -> list[str]:
    """Split a comma separated option, dropping blank entries.

    A blank entry would build a pattern matching everywhere, so a trailing
    comma in the configuration must not change what an option means.
    """
    if not value:
        return []
    return [entry for x in value.split(",") if (entry := x.strip())]


def _last_item(iterable: Iterable[T], /) -> T | None:
    last = None
    for item in iterable:
        last = item
    return last


def _inside_non_overlapping_span(
    spans: tuple[tuple[int, int], ...], match_start: int, match_end: int, /
) -> bool:
    index = bisect_right(spans, (match_start, _AFTER_EVERY_SPAN)) - 1
    if index < 0:
        return False

    span_start, span_end = spans[index]
    return span_start <= match_start and match_end <= span_end


@final
class IgnoredBlockKind(NamedTuple):
    """A kind of block djLint leaves alone."""

    opening: re.Pattern[str]
    closing: re.Pattern[str]
    # For a kind whose blocks nest, what opens or closes one, another tag that
    # may hold such a tag in a string, or a comment, with a group where one is left open.
    nesting: re.Pattern[str] | None

    def end(
        self, item: str, start: int, depth: int = 0, *, in_comment: bool = False
    ) -> tuple[int, int, bool]:
        """Where the block ends in the line, or -1, and what is open in it.

        That is how many blocks of its kind, and whether a comment is. What
        the block holds is text, so only its own end counts.
        """
        if self.nesting is None:
            closing = self.closing.search(item, start)
            return (closing.end() if closing else -1), 0, False

        if in_comment:
            start = item.find("#}", start) + 2
            if start < 2:  # noqa: PLR2004
                return -1, depth, True
        for tag in self.nesting.finditer(item, start):
            if tag["opening"]:
                depth += 1
            elif tag["closing"]:
                if not depth:
                    return tag.end(), 0, False
                depth -= 1
            elif tag["comment"] is not None:
                return -1, depth, True
        return -1, depth, False


@final
class IgnoredBlockOpening(NamedTuple):
    """Where a line opens an ignored block it does not end."""

    start: int
    kind: IgnoredBlockKind
    depth: int
    in_comment: bool


def ignored_block_opening(config: Config, item: str, start: int = 0) -> IgnoredBlockOpening | None:
    """Find the ignored block the line opens from start on and does not end."""
    return _ignored_block_opening(
        item, start, config.ignored_block_opening_pattern, config.ignored_block_kinds
    )


# The line caches are keyed on the patterns rather than on the Config: those
# are the same objects for every Config, so the next one, which the language
# server builds on every change, finds the lines of the last, and an old
# Config isn't held alive by them.
@lru_cache(maxsize=_LINE_CACHE_SIZE)
def _ignored_block_opening(
    item: str, start: int, opening: re.Pattern[str], kinds: tuple[IgnoredBlockKind, ...], /
) -> IgnoredBlockOpening | None:
    """Find the ignored block the line opens from start on and does not end.

    A line holding neither a `<` nor a `{` carries no markup and no
    template syntax, so it opens nothing, and ruling it out that way costs
    far less than asking the pattern.
    """
    if "<" not in item and "{" not in item:
        return None

    while match := opening.search(item, start):
        for kind in kinds:
            if opened := kind.opening.match(item, match.start()):
                start, depth, in_comment = kind.end(item, opened.end())
                if start < 0:
                    return IgnoredBlockOpening(match.start(), kind, depth, in_comment)
                break
    return None


def ignored_block_kind(config: Config, tag: str) -> IgnoredBlockKind | None:
    """Which kind of ignored block a template tag written across lines opens."""
    tag = tag.replace("\n", " ")
    for kind in config.ignored_block_kinds:
        if (opening := kind.opening.match(tag)) and opening.end() == len(tag):
            return kind
    return None


def is_ignored_block_opening(config: Config, item: str) -> bool:
    """Whether the line opens an ignored block it does not close."""
    return ignored_block_opening(config, item) is not None


@lru_cache(maxsize=_SPAN_CACHE_SIZE)
def _trans_block_ends(
    html: str, /, *, non_trimmed: re.Pattern[str], trimmed: re.Pattern[str]
) -> tuple[tuple[int, ...], tuple[int, ...]]:
    return (
        tuple(x.end() for x in non_trimmed.finditer(html)),
        tuple(x.end() for x in trimmed.finditer(html)),
    )


def inside_protected_trans_block(config: Config, html: str, match: re.Match[str]) -> bool:
    """Whether the match closes a trans block whose contents keep their form.

    True means the match sits inside a non trimmed trans block, which is
    not indentable. False means it is indentable: either inside a trimmed
    trans block, or nowhere near one. Only the blocks that end by the end
    of the match count.
    """
    close_block = config.ignored_trans_blocks_closing_pattern.search(match.group())

    if not close_block:
        return False

    non_trimmed_ends, trimmed_ends = _trans_block_ends(
        html,
        non_trimmed=config.ignored_trans_blocks_pattern,
        trimmed=config.trans_trimmed_blocks_pattern,
    )
    non_trimmed_count = bisect_right(non_trimmed_ends, match.end())
    trimmed_count = bisect_right(trimmed_ends, match.end())
    non_trimmed_end = non_trimmed_ends[non_trimmed_count - 1] if non_trimmed_count else 0
    trimmed_end = trimmed_ends[trimmed_count - 1] if trimmed_count else 0

    if non_trimmed_end > trimmed_end:
        if config.ignored_trans_blocks_pattern.search(match.group()):
            return bool(
                config.ignored_trans_blocks_closing_pattern.search(
                    html, non_trimmed_end, match.end()
                )
            )

        return close_block.end() <= non_trimmed_end

    if trimmed_end:
        return close_block.end() > trimmed_end
    return False


def is_safe_closing_tag(config: Config, item: str) -> bool:
    """Whether the line closes an ignored block and can still be indented."""
    return _is_safe_closing_tag(
        item, config.safe_closing_block_pattern, config.safe_closing_tag_pattern
    )


@lru_cache(maxsize=_LINE_CACHE_SIZE)
def _is_safe_closing_tag(
    item: str, inline_blocks: re.Pattern[str], closing: re.Pattern[str], /
) -> bool:
    """Whether the line closes an ignored block and can still be indented.

    A closing tag inside a block the line both opens and closes belongs to
    that block.
    """
    last_inline = _last_item(inline_blocks.finditer(item))
    return bool(closing.search(item, last_inline.end() if last_inline else 0))


@lru_cache(maxsize=_SPAN_CACHE_SIZE)
def _inside_template_block(
    html: str, /, *, template_blocks: re.Pattern[str]
) -> tuple[tuple[int, int], ...]:
    return tuple(x.span() for x in template_blocks.finditer(html))


def inside_template_block(config: Config, html: str, match: SpanMatch) -> bool:
    """Check if a re.Match is inside of a template block."""
    match_start, match_end = match.span()
    return _inside_non_overlapping_span(
        _inside_template_block(html, template_blocks=config.template_blocks_pattern),
        match_start,
        match_end,
    )


def inside_verbatim_trans_block(config: Config, html: str, match: SpanMatch) -> bool:
    """Whether a match is in the text of a trans block that is left as written."""
    return _inside_non_overlapping_span(
        _inside_template_block(html, template_blocks=config.ignored_trans_blocks_pattern),
        *match.span(),
    )


def mask_template_tags(config: Config, html: str) -> tuple[str, list[tuple[str, str]]]:
    """Hide template tags from formatters that parse JS or CSS."""
    if "{%" not in html and "{{" not in html and "{#" not in html:
        return html, []

    replacements: list[tuple[str, str]] = []
    marker_prefix = "__DJLINT_TEMPLATE_TAG_"
    while marker_prefix in html:
        marker_prefix = f"_{marker_prefix}"

    def replace(match: re.Match[str]) -> str:
        marker = f"{marker_prefix}{len(replacements)}__"
        line_start = html.rfind("\n", 0, match.start()) + 1
        line_end = html.find("\n", match.end())
        if line_end < 0:
            line_end = len(html)
        if (
            not html[line_start : match.start()].strip()
            and not html[match.end() : line_end].strip()
        ):
            marker = f"/*{marker}*/"
        replacements.append((marker, match.group()))
        return marker

    # Handlebars' `{{{ x }}}` is read whole rather than up to its first "}}".
    template_tags = (
        rf"\{{{{3}}[^{{}}]*+\}}{{3}}|(?:{config.template_tags})|\{{\#(?:(?!\#\}}).)*\#\}}"
    )
    # So is a trans block whose text has to stay.
    if f"end{KEPT_TRANS}" in html or "endblocktrans" in html:
        template_tags = f"{config.ignored_trans_blocks_pattern.pattern}|{template_tags}"

    return (compile_pattern(template_tags, RE_FLAGS_ISX).sub(replace, html), replacements)


def restore_template_tags(html: str, replacements: list[tuple[str, str]]) -> str:
    """Put masked template tags back after JS or CSS formatting."""
    for marker, replacement in replacements:
        html = html.replace(marker, replacement)
    return html


_UNFORMATTED_BLOCK_PATTERN: Final = compile_pattern(
    r"""
          <!--\s*djlint\:off\s*-->.*?(?:<!--\s*djlint\:on\s*-->|\Z)
        | {\#\s*djlint\:\s*off\s*\#}.*?(?:{\#\s*djlint\:\s*on\s*\#}|\Z)
        | {%\s*comment\s*%\}\s*djlint\:off\s*\{%\s*endcomment\s*%\}.*?(?:{%\s*comment\s*%\}\s*djlint\:on\s*\{%\s*endcomment\s*%\}|\Z)
        | {{!--\s*djlint\:off\s*--}}.*?(?:{{!--\s*djlint\:on\s*--}}|\Z)
        | {{-?\s*/\*\s*djlint\:off\s*\*/\s*-?}}.*?(?:{{-?\s*/\*\s*djlint\:on\s*\*/\s*-?}}|\Z)
    """,
    RE_FLAGS_IMSX,
)
# A line with nothing before the comment that ends a djlint:off block.
_DJLINT_ON_LINE_PATTERN: Final = compile_pattern(
    r"[ \t]*(?:<!--|\{\#|\{%\s*comment\s*%\}|\{\{!--|\{\{-?\s*/\*)\s*djlint\:on\b"
)
_OPENING_HTML_TAG_PATTERN: Final = compile_pattern(r"</?\w")
_RULE_SEPARATOR_PATTERN: Final = compile_pattern(r"\s|,")


def mask_unformatted_blocks(html: str) -> tuple[str, list[tuple[str, str]]]:
    """Hide djlint:off blocks from the formatter pipeline."""
    if "djlint:" not in html:
        return html, []

    replacements: list[tuple[str, str]] = []
    marker_prefix = "__DJLINT_UNFORMATTED_BLOCK_"
    while marker_prefix in html:
        marker_prefix = f"_{marker_prefix}"

    def inside_opening_tag(index: int) -> bool:
        tag_start = html.rfind("<", 0, index)
        return tag_start > html.rfind(">", 0, index) and bool(
            _OPENING_HTML_TAG_PATTERN.match(html[tag_start:])
        )

    def replace(match: re.Match[str]) -> str:
        marker = f"{marker_prefix}{len(replacements)}__"
        replacement = match.group()
        if not inside_opening_tag(match.start()):
            marker = f"/*{marker}*/"
        else:
            line_start = html.rfind("\n", 0, match.start()) + 1
            leading = html[line_start : match.start()]
            if leading and not leading.strip():
                replacement = f"\n{leading}{replacement}"
        replacements.append((marker, replacement))
        return marker

    return (_UNFORMATTED_BLOCK_PATTERN.sub(replace, html), replacements)


def _restore_unformatted_block(html: str, marker: str, replacement: str) -> str:
    def reindent(match: re.Match[str]) -> str:
        indent = match.group(1)
        lines = replacement.split("\n")
        lines[0] = indent + lines[0].lstrip()
        if _DJLINT_ON_LINE_PATTERN.match(lines[-1]):
            lines[-1] = indent + lines[-1].lstrip()
        return "\n".join(lines)

    escaped = re.escape(marker)
    html = re.sub(rf"^([ \t]*){escaped}[ \t]*$", reindent, html, flags=RE_FLAGS_MX)
    if replacement.startswith("\n"):
        html = re.sub(rf"[ \t]*{escaped}", lambda _match: replacement, html, flags=RE_FLAGS_MX)
    return html.replace(marker, replacement)


def restore_unformatted_blocks(html: str, replacements: list[tuple[str, str]]) -> str:
    """Put masked djlint:off blocks back after formatting."""
    for marker, replacement in replacements:
        html = _restore_unformatted_block(html, marker, replacement)
    return html


# Any other tag is stepped over whole, so one written in a string opens nothing,
# and so is an inline comment, `{% # ... %}`, which ends at the first "%}".
_LIQUID_TEXT_OPENING_PATTERN: Final = compile_pattern(
    rf"{{%[-+]?[ ]*(?P<name>raw|comment|highlight)\b(?:(?!%}}|{{%).)*+%}}"
    rf"|{{%[-+]?\s*\#(?:(?!%}}).)*+%}}|{TEMPLATE_TAG_WHOLE}",
    RE_FLAGS_ISX,
)
_LIQUID_TEXT_CLOSING_PATTERNS: Final = MappingProxyType({
    name: compile_pattern(rf"{{%[-+]?[ ]*end{name}[ ]*[-+]?%}}", RE_FLAGS_IX)
    for name in ("raw", "comment", "highlight")
})


def _highlighted_code_spans(html: str) -> list[tuple[int, int]]:
    """Find the code in Liquid's highlight blocks.

    The first end tag ends a block, whatever is in it, so a highlight tag in a
    raw block or a comment is text. A name with no end tag left is not looked
    for again, which keeps a run of unclosed tags linear.
    """
    spans: list[tuple[int, int]] = []
    if "endhighlight" not in html.lower():
        return spans

    end = html.rfind("%}") + 2
    unclosed: set[str] = set()
    position = 0
    while opening := _LIQUID_TEXT_OPENING_PATTERN.search(html, position, end):
        position = opening.end()
        name = (opening.group("name") or "").lower()
        if not name or name in unclosed:
            continue
        closing = _LIQUID_TEXT_CLOSING_PATTERNS[name].search(html, position)
        if closing is None:
            unclosed.add(name)
            continue
        if name == "highlight":
            spans.append((position, closing.start()))
        position = closing.end()
    return spans


def mask_highlighted_code(html: str) -> tuple[str, list[tuple[str, str]]]:
    """Hide the code in Liquid's highlight blocks from the formatter pipeline.

    It can be anything, a `<script>` that is never closed included. The marker
    has a line break after it if the code has any, and is as long as the code
    if not, so the block is laid out the same. It is right after the opening
    tag, which tells the formatter to leave the block alone.
    """
    replacements: list[tuple[str, str]] = []
    spans = _highlighted_code_spans(html)
    if not spans:
        return html, replacements

    marker_prefix = "__DJLINT_HIGHLIGHTED_CODE_"
    while marker_prefix in html:
        marker_prefix = f"_{marker_prefix}"

    parts: list[str] = []
    position = 0
    for start, end in spans:
        code = html[start:end]
        marker = f"{marker_prefix}{len(replacements)}__"
        if "\n" not in code:
            marker = marker.ljust(len(code), "_")
        replacements.append((marker, code))
        parts += html[position:start], marker, "\n" if "\n" in code else ""
        position = end
    return "".join((*parts, html[position:])), replacements


def blank_highlighted_code(html: str) -> str:
    """Blank the code in Liquid's highlight blocks, keeping offsets and lines."""
    parts: list[str] = []
    position = 0
    for start, end in _highlighted_code_spans(html):
        parts += html[position:start], _blank(html[start:end])
        position = end
    return "".join((*parts, html[position:]))


def restore_highlighted_code(html: str, replacements: list[tuple[str, str]]) -> str | None:
    """Put the masked code of Liquid's highlight blocks back after formatting.

    The code has its own whitespace at the edges, so what stands around the
    marker goes: a block in a `<script>` is indented along with it. Returns None
    if a marker is lost.
    """
    parts: list[str] = []
    position = 0
    for marker, code in replacements:
        start = html.find(marker, position)
        if start < 0:
            return None
        before = html[position:start].rstrip()
        parts += before.lstrip() if parts else before, code
        position = start + len(marker)
    rest = html[position:]
    return "".join((*parts, rest.lstrip() if parts else rest))


# A template tag in the opening tag is read whole, so a ">" in one, as in
# data-x="{{ "a > b" }}", does not end the tag and start the body.
_RAW_TEXT_ELEMENT: Final = rf"""
    (?P<opening><(?P<name>script|style|textarea)(?![-.:\w]){TAG_ATTRIBUTES}>)
    (?P<body>.*?)
    (?=</(?P=name)(?![-.:\w]))
"""
_RAW_TEXT_ELEMENT_PATTERN: Final = compile_pattern(_RAW_TEXT_ELEMENT, RE_FLAGS_ISX)
# A comment is stepped over, so a tag written in one, as in
# `<!-- <script> -->`, opens no element that would run on to the next closing
# tag. So is every other opening tag, so a "<!--" in an attribute value, as in
# `title="<!--"`, opens no comment. Reading the tags costs time, so this is
# only used where a comment is.
_RAW_TEXT_ELEMENT_OR_COMMENT_PATTERN: Final = compile_pattern(
    rf"""
      (?P<comment><!--.*?-->)
    | {_RAW_TEXT_ELEMENT}
    | <[a-z][-.:\w]*+{TAG_ATTRIBUTES}>(*SKIP)(*FAIL)
    """,
    RE_FLAGS_ISX,
)

# The same with template comments too, for a caller that blanks the comments. It
# blanks the other opening tags as well, since one can have a comment in it, as
# in `<div {# no <script> here #}>`. Each comment gives up at the next opener
# of its kind, which keeps a run of unclosed ones linear. A quote opens a value
# only after a "=": from a stray one, as in `<a class="b"">`, the tag would run
# on to a ">" in a string of a later script. So would a tag begun in a string of
# a template tag, as in `{% trans '<a href="' %}`, so a template tag is stepped
# over, but for one with a raw text element in it, which is still looked for.
_RAW_TEXT_ELEMENT_OR_ANY_COMMENT_PATTERN: Final = compile_pattern(
    rf"""
      (?P<comment>
          <!--.*?-->
        | (?<!\{{)\{{\#(?:(?!\#\}}|\{{\#).)*+\#\}}
        | \{{%[-+]?\s*+comment\b(?:(?!%\}}|\{{%).)*+%\}}
          (?:(?!\{{%[-+]?\s*+(?:end)?comment\b).)*+
          \{{%[-+]?\s*+endcomment\b(?:(?!%\}}|\{{%).)*+%\}}
        | {TEMPLATE_COMMENT}
      )
    | {_RAW_TEXT_ELEMENT}
    | \{{(?:\{{(?:(?!<(?:script|style|textarea)\b|\}}\}}|\{{\{{).)*+\}}
        |%(?:(?!<(?:script|style|textarea)\b|%\}}|\{{%).)*+%)\}}(*SKIP)(*FAIL)
    | <[a-z][-.:\w]*+
      (?:=\s*+(?:{QUOTED_ATTRIBUTE_VALUE})|{TEMPLATE_TAG_WHOLE}
        |\{{(?:(?!{TAG_START})[^}}])*+\}}|[^<>{{}}=]++|(?!{TAG_START})[<=])*+>
    """,
    RE_FLAGS_ISX,
)


_NON_NEWLINE_PATTERN: Final = compile_pattern(r"[^\n]")


def _blank(text: str) -> str:
    return _NON_NEWLINE_PATTERN.sub(" ", text)


def _blank_raw_text(match: re.Match[str], *, comments: bool) -> str:
    opening = match.group("opening")
    if opening is not None:
        return opening + _blank(match.group("body"))
    if comments:
        return _blank(match.group())
    return match.group()


_RAW_TEXT_TAG_PATTERN: Final = compile_pattern(
    r"<(/?)(script|style|pre|textarea)(?![-.:\w])(>?)", re.I
)


_CODE_BLOCK_OPENING_PATTERN: Final = compile_pattern(r"<\?\K(?:php|python)", re.I)


def _disarm_unclosed_raw_text(html: str, *, closed_by_gt: bool) -> tuple[str, tuple[int, ...]]:
    """Rename the raw text elements, comments and `<?php` blocks that nothing closes.

    A pattern reading a body up to its closing tag reads the rest of the
    file for one that has none, and again from each one after it, so a run
    of them took quadratic time. None of them can match, so renaming them
    changes nothing a pattern finds. Only one character is changed, to an
    "x": the first letter of the name, or the first "-" of a "<!--". That
    keeps the length, and keeps the "<" starting a tag for a pattern that
    stops at one. `closed_by_gt` says whether the closing tag counts only
    with its ">" right after the name, as the ignored block patterns want
    it.

    Returns the html and where the renamed characters are, which a caller
    writing out text of the copy puts back.
    """
    last_closing: dict[str, int] = {}
    openings: list[tuple[int, str]] = []
    for tag in _RAW_TEXT_TAG_PATTERN.finditer(html):
        name = tag.group(2).lower()
        if not tag.group(1):
            openings.append((tag.start(), name))
        elif tag.group(3) or not closed_by_gt:
            last_closing[name] = tag.start()

    # The body starts after the name at the earliest, so a closing tag
    # starting there or later is the only kind that can end it.
    renamed = [
        start + 1 for start, name in openings if last_closing.get(name, -1) < start + 1 + len(name)
    ]
    renamed.extend(_unclosed_comments(html))
    renamed.extend(
        code.start()
        for code in _CODE_BLOCK_OPENING_PATTERN.finditer(html, max(html.rfind("?>"), 0))
    )
    if not renamed:
        return html, ()
    return _renamed(html, renamed), tuple(renamed)


def _unclosed_comments(html: str) -> list[int]:
    """Where the first "-" is of each "<!--" that no "-->" closes."""
    unclosed: list[int] = []
    # A comment's "-->" can start right after its "<!--".
    last_comment_end = html.rfind("-->")
    comment = html.find("<!--", max(last_comment_end - 3, 0))
    while comment >= 0:
        if last_comment_end < comment + 4:
            unclosed.append(comment + 2)
        comment = html.find("<!--", comment + 1)
    return unclosed


def _renamed(html: str, positions: Iterable[int]) -> str:
    """Change the characters at the positions to an "x"."""
    characters = list(html)
    for position in positions:
        characters[position] = "x"
    return "".join(characters)


# Each group of names but the first is a kind: the ignored block patterns let
# the end tag of any name in it close any other.
_BLOCK_TAG_PATTERN: Final = compile_pattern(
    r"\{%[-+]?\s*+(end)?"
    r"(?:(comment)|(blocktrans(?:late)?)|(schema|javascript|style(?:sheet)?))\b",
    re.I,
)


def disarm_unclosed_blocks(html: str) -> str:
    """Rename the `{% comment %}` and other such blocks that no end tag closes.

    It is for the same reason as in `_disarm_unclosed_raw_text`, and a tag with
    another name is still a tag, as long as it was.
    """
    last_closing: dict[int | None, int] = {}
    openings: list[tuple[int, int | None]] = []
    for tag in _BLOCK_TAG_PATTERN.finditer(html):
        kind = tag.lastindex
        if tag.group(1):
            last_closing[kind] = tag.start()
        else:
            openings.append((tag.end(), kind))
    renamed = [end - 1 for end, kind in openings if last_closing.get(kind, -1) < end]
    return _renamed(html, renamed) if renamed else html


def mask_raw_text_bodies(html: str, *, comments: bool = False) -> str:
    """Blank out what the tag tokenizer should not read as markup.

    A raw text element holds text, so the "<" of `var s = "<div>"` opens no
    tag, the apostrophe in `// don't` starts no attribute value, and a
    `{% %}` pair is javascript rather than a template tag. Each body is
    blanked to the same length, keeping offsets and line numbers, so
    positions still index the html that was passed in. `comments` blanks
    the comments as well, those of the template language included, and the
    opening tags of the other elements.
    """
    disarmed, renamed = _disarm_unclosed_raw_text(html, closed_by_gt=False)
    # Without such an element, there is none for a comment to hide.
    if comments and _RAW_TEXT_TAG_PATTERN.search(disarmed):
        pattern = _RAW_TEXT_ELEMENT_OR_ANY_COMMENT_PATTERN
    elif "<!--" in disarmed:
        pattern = _RAW_TEXT_ELEMENT_OR_COMMENT_PATTERN
    else:
        pattern = _RAW_TEXT_ELEMENT_PATTERN
    masked = pattern.sub(partial(_blank_raw_text, comments=comments), disarmed)
    if not renamed:
        return masked

    characters = list(masked)
    for position in renamed:
        characters[position] = html[position]
    return "".join(characters)


# A CDATA section, and what can hold text that only looks like one. One that
# nothing closes is read to the end, so a run of them is read once.
_CDATA_PATTERN: Final = compile_pattern(
    rf"""
      <!\[(?-i:CDATA)\[(?P<cdata>.*?)(?:\]\]>|(?P<unclosed>\Z))
    | {_UNFORMATTED_BLOCK_PATTERN.pattern}
    | <!--.*?-->
    | <\?.*?(?:\?>|\Z)
    | <%(?!\w).*?(?:%>|\Z)
    | \{{%[-+]?\s*+comment\b.*?(?:\{{%[-+]?\s*+endcomment\b|\Z)
    | {TEMPLATE_TAG_WHOLE}
    | <(?P<name>pre|script|style|textarea)(?![-.:\w]){TAG_ATTRIBUTES}>
      .*?</(?P=name)>
    | <[a-z][-.:\w]*+{TAG_ATTRIBUTES}>
    """,
    RE_FLAGS_ISX,
)
_KEPT_CDATA_PATTERN: Final = compile_pattern(rf"<!\[CDATA\[\K{KEPT_CDATA}+")
# The template tags in one. What is in a comment or a raw block is no tag, and one
# that nothing closes ends at the next opener of its kind.
_CDATA_TAG_PATTERN: Final = compile_pattern(
    r"\{%[-+~]?\s*+(?P<raw>comment|raw|verbatim)\b(?:(?!\{%[-+~]?\s*+(?:end)?(?P=raw)\b).)*+"
    rf"\{{%[-+~]?\s*+end(?P=raw)\b(?:(?!%\}}).)*+%\}}|{TEMPLATE_TAG_WHOLE}",
    RE_FLAGS_IS,
)
_TAG_NAME_PATTERN: Final = compile_pattern(r"\{%[-+~]?\s*+(?P<end>end)?(?P<name>\w+)", re.I)
_END_TAG_NAME_PATTERN: Final = compile_pattern(r"\{%[-+~]?\s*+end(\w+)", re.I)


def _reaches_past_cdata(contents: str, block_names: set[str]) -> bool:
    """Whether a CDATA section holds only a part of a djlint:off or a template block."""
    # Only a djlint:off left open gets to the character after the contents.
    unformatted = _UNFORMATTED_BLOCK_PATTERN.finditer(f"{contents}]")
    if any(block.end() > len(contents) for block in unformatted):
        return True
    opened: dict[str, int] = {}
    for tag in _CDATA_TAG_PATTERN.finditer(contents):
        name = None if tag["raw"] else _TAG_NAME_PATTERN.match(tag.group())
        if name is None or name["name"].lower() not in block_names:
            continue
        block = name["name"].lower()
        # `{% set a = 1 %}` opens nothing, `{% set a | f(b=1) %}` does.
        if block == "set" and "=" in tag.group().partition("|")[0]:
            continue
        opened[block] = opened.get(block, 0) + (-1 if name["end"] else 1)
        if opened[block] < 0:
            return True
    return any(opened.values())


def mask_cdata(html: str) -> tuple[str, list[str]]:
    """Hide what is in the CDATA sections from the formatter pipeline.

    It is text, so its whitespace and its tags have to stay. One character stands
    for each of its own, so a line is as long as before.
    """
    contents: list[str] = []
    if "<![CDATA[" not in html or KEPT_CDATA in html:
        return html, contents

    block_names = {name.lower() for name in _END_TAG_NAME_PATTERN.findall(html)}
    parts: list[str] = []
    position = 0
    for match in _CDATA_PATTERN.finditer(_disarm_unclosed_raw_text(html, closed_by_gt=True)[0]):
        start, end = match.span("cdata")
        text = html[start:end] if match["unclosed"] is None else ""
        if text and not _reaches_past_cdata(text, block_names):
            contents.append(text)
            parts += html[position:start], KEPT_CDATA * len(text)
            position = end
    return "".join((*parts, html[position:])), contents


def restore_cdata(html: str, contents: list[str]) -> str:
    """Put what is in the CDATA sections back after formatting."""
    if not contents:
        return html
    remaining = iter(contents)
    return _KEPT_CDATA_PATTERN.sub(lambda _match: next(remaining), html)


@lru_cache(maxsize=_SPAN_CACHE_SIZE)
def tokenize_markup(html: str) -> tuple[TagToken, ...]:
    """Tokenize the tags of a document, skipping raw text bodies.

    The names are the ones in the template, also of the elements that
    `hold_closed_elements()` renamed.
    """
    tokens = tuple(tokenize_tags(mask_raw_text_bodies(html)))
    if HELD_NAME_LETTER not in html:
        return tokens
    return tuple(
        replace(token, name=HELD_ELEMENTS[len(token.name)])
        if token.name[1:2] == HELD_NAME_LETTER and len(token.name) in HELD_ELEMENTS
        else token
        for token in tokens
    )


_QUOTED_VALUE_PATTERN: Final = compile_pattern(
    rf"=\s*+(?P<value>{QUOTED_ATTRIBUTE_VALUE})", RE_FLAGS_IS
)


@lru_cache(maxsize=_SPAN_CACHE_SIZE)
def _html_attribute_spans(html: str, /) -> tuple[tuple[int, int], ...]:
    return tuple(
        (token.name_end, token.attributes_end)
        for token in tokenize_tags(html)
        if token.name_end < token.attributes_end
    )


def inside_html_attribute(html: str, match: SpanMatch) -> bool:
    """Check if a re.Match is inside of an html attribute."""
    match_start, match_end = match.span()
    return _inside_non_overlapping_span(_html_attribute_spans(html), match_start, match_end)


def quoted_attribute_values(html: str) -> Iterator[re.Match[str]]:
    """Yield the quoted attribute values, each as the group "value"."""
    for start, end in _html_attribute_spans(html):
        yield from _QUOTED_VALUE_PATTERN.finditer(html, start, end)


def enclosing_attribute_quote(html: str, position: int) -> str | None:
    """Return the quote of the html attribute value that holds a position."""
    spans = _html_attribute_spans(html)
    index = bisect_right(spans, (position, _AFTER_EVERY_SPAN)) - 1
    if index < 0 or position >= spans[index][1]:
        return None
    for value in _QUOTED_VALUE_PATTERN.finditer(html, *spans[index]):
        if value.start("value") < position < value.end():
            return value["value"][0]
    return None


@lru_cache(maxsize=_SPAN_CACHE_SIZE)
def _markup_value_spans(html: str, /) -> tuple[tuple[int, int], ...]:
    return tuple(
        value.span("value")
        for token in tokenize_markup(html)
        for value in _QUOTED_VALUE_PATTERN.finditer(html, token.name_end, token.attributes_end)
    )


def is_text_of_an_attribute(html: str, position: int) -> bool:
    """Whether a quoted attribute value of the page's own markup holds a position.

    A quote left open in a script, as in `'<a title="'`, opens no value here.
    """
    return _inside_non_overlapping_span(_markup_value_spans(html), position, position + 1)


def ends_inside_html_attribute(html: str, match: SpanMatch) -> bool:
    """Check if the last character of a re.Match is inside an html attribute.

    A pattern that reads a tag up to its first ">" stops early at one in a
    template string, as in `class="{{ x|default:"a>b" }}"`, and what it
    matched is then only the start of the tag.
    """
    match_end = match.span()[1]
    return _inside_non_overlapping_span(_html_attribute_spans(html), match_end - 1, match_end)


@lru_cache(maxsize=_SPAN_CACHE_SIZE)
def _inside_ignored_linter_block(
    html: str, /, *, ignored_linter_blocks: re.Pattern[str]
) -> tuple[tuple[int, int], ...]:
    return tuple(x.span() for x in ignored_linter_blocks.finditer(html))


def inside_ignored_linter_block(config: Config, html: str, match: SpanMatch) -> bool:
    """Check if a re.Match is inside of a ignored linter block."""
    match_start, match_end = match.span()
    return _inside_non_overlapping_span(
        _inside_ignored_linter_block(
            html, ignored_linter_blocks=config.ignored_linter_blocks_pattern
        ),
        match_start,
        match_end,
    )


def _inside_ignored_block(
    html: str, /, *, ignored_blocks: re.Pattern[str], ignored_inline_blocks: re.Pattern[str]
) -> tuple[tuple[int, int], ...]:
    html = disarm_unclosed_blocks(html)
    return tuple(
        x.span()
        for x in itertools.chain(
            ignored_blocks.finditer(html), ignored_inline_blocks.finditer(html)
        )
    )


@lru_cache(maxsize=_SPAN_CACHE_SIZE)
def _ignored_block_reach(
    html: str, /, *, ignored_blocks: re.Pattern[str], ignored_inline_blocks: re.Pattern[str]
) -> tuple[tuple[int, ...], tuple[int, ...]]:
    """Where the ignored blocks start, and how far those up to each reach.

    Blocks can nest and overlap, so a span lies inside one when a block
    starting at or before it reaches past its end, which a bisection finds
    instead of a look at every block, once for each tag of the document.
    """
    starts: list[int] = []
    reach: list[int] = []
    furthest = -1
    for start, end in sorted(
        _inside_ignored_block(
            _disarm_unclosed_raw_text(html, closed_by_gt=True)[0],
            ignored_blocks=ignored_blocks,
            ignored_inline_blocks=ignored_inline_blocks,
        )
    ):
        furthest = max(furthest, end)
        starts.append(start)
        reach.append(furthest)
    return tuple(starts), tuple(reach)


def ignored_block_spans(config: Config, html: str) -> list[tuple[int, int]]:
    """Where the ignored blocks start and end, with those that overlap as one."""
    starts, reach = _ignored_block_reach(
        html,
        ignored_blocks=config.ignored_blocks_pattern,
        ignored_inline_blocks=config.ignored_inline_blocks_ix_pattern,
    )
    spans: list[tuple[int, int]] = []
    for start, end in zip(starts, reach, strict=True):
        if spans and start < spans[-1][1]:
            spans[-1] = (spans[-1][0], end)
        else:
            spans.append((start, end))
    return spans


def unbreakable_spans(config: Config, html: str) -> list[tuple[int, int]]:
    """Where the ignored blocks and the insides of the template tags start and end.

    Those that overlap are one. A template tag's own delimiters are left out:
    they tell whether what the tag stands against is rendered.
    """
    template_tags = _inside_template_block(html, template_blocks=config.template_blocks_pattern)
    spans: list[tuple[int, int]] = []
    for start, end in sorted((
        *ignored_block_spans(config, html),
        *((start + 2, end - 2) for start, end in template_tags),
    )):
        if spans and start < spans[-1][1]:
            spans[-1] = (spans[-1][0], max(spans[-1][1], end))
        else:
            spans.append((start, end))
    return spans


def inside_ignored_block_span(config: Config, html: str, start: int, end: int) -> bool:
    """Whether a span of the html lies inside an ignored block."""
    starts, reach = _ignored_block_reach(
        html,
        ignored_blocks=config.ignored_blocks_pattern,
        ignored_inline_blocks=config.ignored_inline_blocks_ix_pattern,
    )
    index = bisect_right(starts, start)
    return index > 0 and reach[index - 1] >= end


def breaks_an_ignored_block(config: Config, html: str, position: int) -> bool:
    """Whether a line break written here would land inside an ignored block.

    The point is tested rather than the tag, so a break placed against the
    outside edge of a block is allowed: the closing tag of a `<script>` is
    part of the element, but the position after it is not.
    """
    starts, reach = _ignored_block_reach(
        html,
        ignored_blocks=config.ignored_blocks_pattern,
        ignored_inline_blocks=config.ignored_inline_blocks_ix_pattern,
    )
    index = bisect_left(starts, position)
    return index > 0 and reach[index - 1] > position


def inside_ignored_block(config: Config, html: str, match: SpanMatch) -> bool:
    """Do not add whitespace if the tag is in a non indent block."""
    return inside_ignored_block_span(config, html, *match.span())


@lru_cache(maxsize=_SPAN_CACHE_SIZE)
def _child_of_unformatted_block(
    html: str, /, *, unformatted_blocks: re.Pattern[str], unformatted_blocks_coarse: re.Pattern[str]
) -> tuple[tuple[int, int], ...]:
    if not unformatted_blocks_coarse.search(html):
        return ()
    return tuple(x.span() for x in unformatted_blocks.finditer(html))


def child_of_unformatted_block(config: Config, html: str, match: SpanMatch) -> bool:
    """Do not add whitespace if the tag is in a non indent block."""
    match_start, match_end = match.span()
    for ignored_match_start, ignored_match_end in _child_of_unformatted_block(
        html,
        unformatted_blocks=config.unformatted_blocks_pattern,
        unformatted_blocks_coarse=config.unformatted_blocks_coarse_pattern,
    ):
        if ignored_match_start < match_start and match_end <= ignored_match_end:
            return True
    return False


def child_of_ignored_block(config: Config, html: str, match: SpanMatch) -> bool:
    """Do not add whitespace if the tag is in a non indent block."""
    match_start, match_end = match.span()
    starts, reach = _ignored_block_reach(
        html,
        ignored_blocks=config.ignored_blocks_pattern,
        ignored_inline_blocks=config.ignored_inline_blocks_ix_pattern,
    )
    index = bisect_left(starts, match_start)
    return index > 0 and reach[index - 1] >= match_end


@lru_cache(maxsize=_SPAN_CACHE_SIZE)
def _merged_ignored_blocks(
    html: str, /, *, ignored_blocks: re.Pattern[str], ignored_inline_blocks: re.Pattern[str]
) -> tuple[tuple[int, int], ...]:
    """The ignored spans, sorted and merged so a lookup can bisect them.

    Merging preserves which points are covered, and the two patterns are
    searched separately, so the raw spans arrive as two sorted runs that
    can overlap each other.

    The comments nothing closes are renamed first, as in
    `_disarm_unclosed_raw_text`. A raw text element nothing closes is
    left alone: these patterns read its body to the end of the file, once.
    """
    unclosed = _unclosed_comments(html)
    if unclosed:
        html = _renamed(html, unclosed)
    merged: list[tuple[int, int]] = []
    for start, end in sorted(
        _inside_ignored_block(
            html, ignored_blocks=ignored_blocks, ignored_inline_blocks=ignored_inline_blocks
        )
    ):
        if merged and start <= merged[-1][1]:
            if end > merged[-1][1]:
                merged[-1] = (merged[-1][0], end)
        else:
            merged.append((start, end))
    return tuple(merged)


def lint_ignored_block_spans(config: Config, html: str) -> tuple[tuple[int, int], ...]:
    """The spans of the blocks the linter skips, sorted and merged.

    A raw text element's span holds its body only, so the attributes of
    its opening tag are still there for a rule to read.
    """
    return _merged_ignored_blocks(
        html,
        ignored_blocks=config.lint_ignored_blocks_pattern,
        ignored_inline_blocks=config.lint_ignored_inline_blocks_ix_pattern,
    )


def overlaps_ignored_block(config: Config, html: str, match: SpanMatch) -> bool:
    """Check if a match is in a block the linter skips.

    Uses the lint spans, which cover the tag closing a script/style block;
    the formatter's stop short of it so it can still be indented.

    A match need not lie wholly inside the block: poorly built html tends
    to straddle one and should be skipped all the same. Spans are half
    open, so a match that only touches an ignored block, as in
    `{% if x %}{# comment #}`, starts and ends outside of it.
    """
    spans = lint_ignored_block_spans(config, html)
    if not spans:
        return False

    match_start, match_end = match.span()
    index = bisect_right(spans, (match_start, _AFTER_EVERY_SPAN)) - 1
    if index >= 0:
        start, end = spans[index]
        if start <= match_start < end:
            return True

    index = bisect_left(spans, (match_end,)) - 1
    return index >= 0 and match_end <= spans[index][1]


@lru_cache(maxsize=_SPAN_CACHE_SIZE)
def _inside_ignored_rule(
    html: str, /, *, ignored_rules: tuple[re.Pattern[str], ...]
) -> tuple[tuple[int, int, frozenset[str], bool], ...]:
    rule_spans = []
    for rule_pattern in ignored_rules:
        for ignored_match in rule_pattern.finditer(html):
            ignored_match_start, ignored_match_end = ignored_match.span()
            rule_names = ignored_match.group(1).strip()
            rule_spans.append((
                ignored_match_start,
                ignored_match_end,
                frozenset(x for x in _RULE_SEPARATOR_PATTERN.split(rule_names) if x),
                not rule_names,
            ))
    return tuple(rule_spans)


def inside_ignored_rule(config: Config, html: str, match: SpanMatch, rule: str) -> bool:
    """Check if match is inside an ignored pattern.

    Spans are half open, so a match ending exactly where a pragma starts is
    outside of it. A bare pragma ignores every rule, so it only covers
    matches ending inside it; a match merely wrapping one, such as a whole
    `<div ... {# djlint:off #} ... >` tag, keeps being checked, otherwise
    rules that pair tags would lose track of it.
    """
    match_start, match_end = match.span()
    return any(
        (ignored_start < match_end and match_start < ignored_end and rule in ignored_rule_names)
        or (ignore_all_rules and ignored_start < match_end <= ignored_end)
        for (
            ignored_start,
            ignored_end,
            ignored_rule_names,
            ignore_all_rules,
        ) in _inside_ignored_rule(html, ignored_rules=config.ignored_rule_patterns)
    )


@final
class Span(NamedTuple):
    """Where a finding sits, standing in for the pattern match."""

    start: int
    end: int

    def span(self) -> tuple[int, int]:
        """Return the source span."""
        return self.start, self.end


@final
@dataclass(repr=False, eq=False, frozen=True, match_args=False, kw_only=True, slots=True)
class DjangoTemplate:
    """What Django's template lexer reads in a document.

    `comments` are the `{# #}` comments. `stray_openers` are the `{%`, `{{`
    and `{#` read as text, as nothing closes them on their line, each with
    where the next closing of its kind starts, or -1. Neither holds what
    is inside a `{% verbatim %}` block, which Django prints as written, or
    a `{% comment %}` block, which it drops. `comment_blocks` are those
    blocks, from the opening tag to past the closing one, or to the end of
    a document that never closes one.
    """

    comments: tuple[Span, ...]
    stray_openers: tuple[tuple[int, int], ...]
    comment_blocks: tuple[Span, ...]


_DJANGO_OPENER_PATTERN: Final = compile_pattern(r"\{[%{\#]")
_DJANGO_CLOSINGS: Final = MappingProxyType({"%": "%}", "{": "}}", "#": "#}"})


@lru_cache(maxsize=_SPAN_CACHE_SIZE)
def read_django_template(html: str) -> DjangoTemplate:
    """Read a template the way Django's lexer and parser do.

    Django finds its tags with `{%.*?%}|{{.*?}}|{#.*?#}`, whose `.` stops at
    a line break, so a tag ends on the line it opens on or is text. Inside
    `{% verbatim %}` every tag but its closing one is text, and
    `{% comment %}` drops everything up to the first `{% endcomment %}`;
    both closings are matched by their stripped contents, as Django does.

    Openers come in order, so each search below starts at or past the last
    one for the same text, and a result still ahead is used again: a run of
    openers that share one closing, or have none, then costs a lookup each
    rather than a read to the end of the file.
    """
    found: dict[str, int] = {}

    def find(text: str, start: int) -> int:
        position = found.get(text)
        if position is None or 0 <= position < start:
            position = html.find(text, start)
            found[text] = position
        return position

    comments: list[Span] = []
    stray_openers: list[tuple[int, int]] = []
    comment_blocks: list[Span] = []
    verbatim_closing = ""
    comment_block_start = -1
    position = 0
    while (opener := _DJANGO_OPENER_PATTERN.search(html, position)) is not None:
        start = opener.start()
        kind = html[start + 1]
        closing = find(_DJANGO_CLOSINGS[kind], start + 2)
        line_end = find("\n", start)
        read = not verbatim_closing and comment_block_start < 0
        if closing < 0 or 0 <= line_end < closing:
            if read:
                stray_openers.append((start, closing))
            # the second brace of "{{" can still open a tag, as in "{{#"
            position = start + 1
            continue

        # a tag opening on the second brace of a stray "{{" leaves only
        # the first brace as text
        if stray_openers and stray_openers[-1][0] == start - 1:
            stray_openers.pop()
        position = closing + 2
        if kind == "#":
            if read:
                comments.append(Span(start, position))
        elif kind == "%":
            contents = html[start + 2 : closing].strip()
            if verbatim_closing:
                if contents == verbatim_closing:
                    verbatim_closing = ""
            elif contents[:9] in {"verbatim", "verbatim "}:
                verbatim_closing = f"end{contents}"
            elif comment_block_start >= 0:
                if contents == "endcomment":
                    comment_blocks.append(Span(comment_block_start, position))
                    comment_block_start = -1
            elif contents.split(maxsplit=1)[:1] == ["comment"]:
                comment_block_start = start

    if comment_block_start >= 0:
        comment_blocks.append(Span(comment_block_start, len(html)))
    return DjangoTemplate(
        comments=tuple(comments),
        stray_openers=tuple(stray_openers),
        comment_blocks=tuple(comment_blocks),
    )


# A tag in a string or a comment, as in `{{t "{{#if}}"}}`, is text.
_BRANCHED_BLOCK_PATTERN: Final = compile_pattern(
    r"""
      \{%[-+]?\s*(?:
          (?P<statement>if|for|ifchanged|ifequal|ifnotequal|unless|case)\b
        | end(?P<statement_end>if|for|ifchanged|ifequal|ifnotequal|unless|case)\b
        | (?P<statement_branch>else|elif|elsif|elseif|empty|when)\b
      )
    | (?<!\{)\{\{[-~]?\s*(?:
          [\#^][*>]?\s*(?P<section>[^\s~}]++)
        | /(?!\*)\s*(?P<section_end>[^\s~}]++)
        | (?P<action>if|range|with|block|define)\s+(?=[^\s}|])
        | (?P<action_end>end)(?=[\s}-])
        | (?P<action_branch>else(?=[\s~}-])|\^(?=\s*~?\}\}))
      )
    """
    rf"{TEMPLATE_EXPRESSION_REST}|(?:{TEMPLATE_COMMENT}|{TEMPLATE_EXPRESSION})(*SKIP)(*FAIL)",
    re.S | re.X,
)


def branched_blocks(html: str) -> tuple[tuple[tuple[int, int], ...], ...]:
    """Branch spans of every complete block, conditional or not.

    A for block takes branches of its own, since jinja spells its empty
    case {% else %} and django spells it {% empty %}. Without that, the
    else of a for nested in an if would end the if's own branch. For the
    same reason every Handlebars section counts, whatever its helper is
    named, as any of them can hold an {{else}}.

    An end tag closes the last block open under its name, and a block left
    open inside that one is dropped. Go's {{end}} names none, so it closes
    the innermost block if that is Go's.
    """
    complete: list[tuple[tuple[int, int], ...]] = []
    open_blocks: list[tuple[str | None, list[tuple[int, int]], int]] = []
    for match in _BRANCHED_BLOCK_PATTERN.finditer(html):
        if match["action"]:
            open_blocks.append((None, [], match.end()))
        elif opened := match["statement"] or match["section"]:
            open_blocks.append((opened, [], match.end()))
        elif not open_blocks:
            continue
        elif match["statement_branch"] or match["action_branch"]:
            name, branches, start = open_blocks[-1]
            branches.append((start, match.start()))
            open_blocks[-1] = (name, branches, match.end())
        else:
            closed = match["statement_end"] or match["section_end"]
            index = len(open_blocks) - 1
            while closed and index >= 0 and open_blocks[index][0] != closed:
                index -= 1
            if index < 0 or open_blocks[index][0] != closed:
                continue
            _, branches, start = open_blocks[index]
            branches.append((start, match.start()))
            complete.append(tuple(branches))
            del open_blocks[index:]
    return tuple(complete)


@final
class _Branch(NamedTuple):
    """A branch of a block, inside a branch of the block around it."""

    block: int
    branch: int
    outer: _Branch | None


def branch_contexts(html: str) -> Callable[[int], dict[int, int]]:
    """Look up the blocks around a position, each with the branch it is in.

    Blocks nest, so which branches a position is in changes only where one
    starts or ends, and the last such place before the position tells it.
    """
    edges = sorted(
        edge
        for block, branches in enumerate(branched_blocks(html))
        for branch, (start, end) in enumerate(branches)
        if start < end
        for edge in ((start, block, branch), (end, block, -1))
    )
    positions = tuple(position for position, _, _ in edges)
    innermost: list[_Branch | None] = [None]
    for _, block, branch in edges:
        current = innermost[-1]
        if branch >= 0:
            innermost.append(_Branch(block, branch, current))
        else:
            innermost.append(current.outer if current else None)

    contexts: dict[int, dict[int, int]] = {}

    def context_at(position: int) -> dict[int, int]:
        edge_count = bisect_right(positions, position)
        context = contexts.get(edge_count)
        if context is None:
            context = contexts[edge_count] = {}
            current = innermost[edge_count]
            while current:
                context[current.block] = current.branch
                current = current.outer
        return context

    return context_at


def mutually_exclusive(a: dict[int, int], b: dict[int, int]) -> bool:
    """Whether two positions are in sibling branches of a block."""
    return any(b.get(block, branch) != branch for block, branch in a.items())
