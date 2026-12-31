"""Compress html.

1. flatten attributes
"""

from __future__ import annotations

from bisect import bisect_left
from typing import TYPE_CHECKING

from djlint.const import (
    COLLAPSIBLE_WHITESPACE,
    HTML_TAG_NAMES,
    HTML_VOID_ELEMENTS,
    KEPT_TRANS,
    QUOTED_ATTRIBUTE_VALUE,
    TEMPLATE_TAG_WHOLE,
)
from djlint.formatter.attributes import normalize_attributes, sort_attributes
from djlint.formatter.class_attributes import encode_attribute_newlines
from djlint.formatter.tokenizer import tokenize_tags
from djlint.helpers import (
    RE_FLAGS_IS,
    RE_FLAGS_ISX,
    child_of_unformatted_block,
    ignored_block_spans,
    mask_raw_text_bodies,
)
from djlint.patterns import compile_pattern

if TYPE_CHECKING:
    from typing import Final

    import regex as re

    from djlint.formatter.tokenizer import TagToken
    from djlint.settings import Config

_TEMPLATE_COMMENT_BLOCK_PATTERN: Final = compile_pattern(
    r"{%[-+]?[ ]*comment\b(?:(?!%}).)*?%}(?:(?!djlint:(?:off|on)).)*?(?={%[-+]?[ ]*endcomment[ ]*[-+]?%})",
    RE_FLAGS_ISX,
)


_TEMPLATE_COMMENT_PROFILES: Final = frozenset((
    "all",
    "askama",
    "django",
    "jinja",
    "nunjucks",
    "tera",
))


_LOOSE_ATTRIBUTE_SPACING_PATTERN: Final = compile_pattern(
    rf"{QUOTED_ATTRIBUTE_VALUE}|{TEMPLATE_TAG_WHOLE}|[ \t]+=[ \t]*|=[ \t]+|[ \t]{{2,}}", RE_FLAGS_IS
)


_RAW_OPENER_OR_TEMPLATE_TAG_PATTERN: Final = compile_pattern(
    rf"\{{%[-+]?\s*(?P<raw>comment|raw|verbatim)\b|{TEMPLATE_TAG_WHOLE}", RE_FLAGS_IS
)
_RAW_CLOSER_PATTERNS: Final = {
    name: compile_pattern(rf"\{{%[-+]?\s*end{name}\b[^%{{}}]*%\}}", RE_FLAGS_IS)
    for name in ("comment", "raw", "verbatim")
}
_GOLANG_COMMENT_ON_NEXT_LINE_PATTERN: Final = compile_pattern(
    r"\A\{\{-[ \t]*\n\s*(?=/\*.*\*/\s*-?\}\}\Z)", RE_FLAGS_IS
)


def _tighten_spacing(match: re.Match[str]) -> str:
    text = match.group()
    if not text.strip(COLLAPSIBLE_WHITESPACE):
        return " "
    return "=" if text.strip(COLLAPSIBLE_WHITESPACE) == "=" else text


def _normalize_spacing(attributes: str, config: Config) -> str:
    """Drop the slack around "=" and between the attributes of a tag.

    Rebuilding the attributes drops it, so a tag measured with the
    slack is spread and then measures short enough to be put back on
    one line, spreading again on the next run. A tag that stays as
    written keeps its spacing: quoted values and template tags are
    matched first, so their own whitespace is left alone either way.
    """
    if len(attributes.strip(COLLAPSIBLE_WHITESPACE)) < config.max_attribute_length:
        return attributes
    return _LOOSE_ATTRIBUTE_SPACING_PATTERN.sub(_tighten_spacing, attributes)


def _same_length_blank(match: re.Match[str]) -> str:
    return " " * len(match.group())


def _tokenizer_source(html: str, config: Config) -> str:
    """Blank out what the tag tokenizer should not read as markup.

    A raw text element holds text: the "<" of `var s = "<div>"` inside a
    `<script>` opens no tag, and rewriting it would change what the page
    shows. Template comments are skipped for the same reason, and so are
    the blocks a filter or a translation reads as text: `<br/>` rewritten
    in a `{% blocktrans %}` is a message no translation has. Each is
    replaced by a blank of the same length, so a token's offsets still
    index the original html.
    """
    html = mask_raw_text_bodies(html)

    if config.profile in _TEMPLATE_COMMENT_PROFILES:
        if "{#" in html:
            html = config.unformatted_blocks_pattern.sub(_same_length_blank, html)
        if "comment" in html:
            html = _TEMPLATE_COMMENT_BLOCK_PATTERN.sub(_same_length_blank, html)

    if "endblocktrans" in html or "endfilter" in html or KEPT_TRANS in html:
        html = config.verbatim_text_blocks_pattern.sub(_same_length_blank, html)
    return html


def _join_golang_comments(html: str, config: Config) -> str:
    """Put a Go comment on the line of its "{{-".

    Go reads a comment only one whitespace character after the "{{-", so with
    any indentation the template no longer parses.
    """
    if "{{-" not in html or "/*" not in html:
        return html

    ignored = ignored_block_spans(config, html)
    parts: list[str] = []
    unclosed: set[str] = set()
    written = position = 0
    while match := _RAW_OPENER_OR_TEMPLATE_TAG_PATTERN.search(html, position):
        start, position = match.span()
        # The comment is an ignored block of its own.
        index = bisect_left(ignored, (start, 0)) - 1
        if index >= 0 and ignored[index][1] > start:
            # A raw tag in here is text, so it hides nothing after the block.
            position = ignored[index][1]
            continue
        if raw := match["raw"]:
            # What is in the block is text, up to the first tag that closes it.
            # Without one the opener is text itself, and so is any after it.
            name = raw.lower()
            if name not in unclosed:
                if closer := _RAW_CLOSER_PATTERNS[name].search(html, position):
                    position = closer.end()
                else:
                    unclosed.add(name)
            continue
        parts += (
            html[written:start],
            _GOLANG_COMMENT_ON_NEXT_LINE_PATTERN.sub("{{- ", match.group()),
        )
        written = position
    return "".join((*parts, html[written:]))


def compress_html(html: str, config: Config) -> str:
    """Compress html."""
    html = _join_golang_comments(html, config)
    source = _tokenizer_source(html, config)

    def _fix_case(tag: str) -> str:
        if not config.ignore_case and tag.lower() in HTML_TAG_NAMES:
            return tag.lower()

        if not config.ignore_case and tag.lower() == "doctype":
            return "DOCTYPE"
        return tag

    def _clean_tag(token: TagToken) -> str:
        """Flatten multiline attributes back to one line and quote values.

        A tag opening an ignored block still has its own attributes
        formatted, so `<textarea class="..." id="...">` is tidied while its
        contents are left alone.
        """
        if child_of_unformatted_block(config, html, token):
            return html[token.start : token.end]

        open_bracket = html[token.start : token.name_start]
        tag = _fix_case(token.name)

        # A template comment after the last attribute was blanked for the
        # tokenizer, which ends the attributes before it; it is still part
        # of the tag and is kept where it was written.
        attributes_end = token.attributes_end
        close = source.rfind("/" if token.self_closing else ">", attributes_end, token.end)
        if close > attributes_end:
            attributes_end += len(html[attributes_end:close].rstrip(COLLAPSIBLE_WHITESPACE))

        raw_attributes = html[token.name_end : attributes_end]
        attributes = ""
        if raw_attributes:
            leading = " " if raw_attributes[0].isspace() else ""
            flattened = " ".join(
                x.strip(COLLAPSIBLE_WHITESPACE)
                for x in encode_attribute_newlines(raw_attributes, config)
                .strip(COLLAPSIBLE_WHITESPACE)
                .split("\n")
            )
            normalized = normalize_attributes(config, flattened)
            attributes = leading + _normalize_spacing(sort_attributes(config, normalized), config)
        if config.close_void_tags and tag.lower() in HTML_VOID_ELEMENTS:
            close_bracket = " />"
        else:
            close_bracket = " />" if token.self_closing else ">"

        return f"{open_bracket}{tag}{attributes}{close_bracket}"

    output: list[str] = []
    previous_end = 0
    for token in tokenize_tags(source):
        output.extend((html[previous_end : token.start], _clean_tag(token)))
        previous_end = token.end
    output.append(html[previous_end:])
    return "".join(output)
