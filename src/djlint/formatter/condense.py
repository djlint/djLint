"""Condense HTML.

1. Put short html tags back on one line
2. Put short template tags back on one line
"""

from __future__ import annotations

from collections import deque
from enum import Enum, auto
from functools import partial
from typing import TYPE_CHECKING, final

import regex as re

from djlint.const import COLLAPSIBLE_WHITESPACE, HTML_INLINE_ELEMENTS, TAG_ATTRIBUTES
from djlint.formatter.attributes import format_attributes
from djlint.formatter.expand import has_rendered_text
from djlint.formatter.tokenizer import tokenize_tags
from djlint.helpers import (
    RE_FLAGS_IMS,
    RE_FLAGS_IMSX,
    RE_FLAGS_IMX,
    RE_FLAGS_IX,
    RE_FLAGS_MSX,
    YAML_FRONT_MATTER,
    inside_html_attribute,
    inside_ignored_block,
    inside_ignored_block_span,
    inside_protected_trans_block,
    is_ignored_block_opening,
    is_safe_closing_tag,
    split_option_list,
)
from djlint.patterns import compile_pattern

if TYPE_CHECKING:
    from typing import Final

    from djlint.settings import Config


_YAML_FRONT_MATTER_PATTERN: Final = compile_pattern(YAML_FRONT_MATTER, RE_FLAGS_MSX)

_COLLAPSIBLE_WHITESPACE_CHARS: Final = frozenset(COLLAPSIBLE_WHITESPACE)
_RAW_TEXT_ELEMENTS: Final = frozenset(("script", "style"))
# Jinja and nunjucks strip the whitespace on the marked side of a tag. The
# "+" marker asks for it to be kept, so only "-" counts here.
_STRIPS_WHITESPACE_BEFORE: Final = compile_pattern(r"\{[{%#]-")
_STRIPS_WHITESPACE_AFTER: Final = ("-%}", "-}}", "-#}")
# Tags whose body is put in another place: a parent template, the variable of a
# capture or the call of a component.
_RENDERS_ELSEWHERE: Final = frozenset(("block", "capture", "component"))


@final
class _Neighbour(Enum):
    """Whether what stands beside a block renders the space beside it.

    Css collapses a run of whitespace to one space, so a whitespace
    neighbour, or the edge of the page, already renders that space and the
    block need not carry one of its own. Anything else does not, and a
    neighbour djLint cannot see is counted as anything else.
    """

    COLLAPSES = auto()
    RENDERS = auto()


def _neighbour(character: str) -> _Neighbour:
    if not character or character in _COLLAPSIBLE_WHITESPACE_CHARS:
        return _Neighbour.COLLAPSES
    return _Neighbour.RENDERS


_COLLAPSIBLE_WHITESPACE_PATTERN: Final = compile_pattern(f"[{re.escape(COLLAPSIBLE_WHITESPACE)}]+")

_CLOSING_LINE_PATTERN: Final = compile_pattern(r"[ \t]*(?:</|\{%[-+]?\s*end|\{\{/)")

_COMMENT_LINE_PATTERN: Final = compile_pattern(r"[ \t]*(?:\{#[^\n]*?#\}|<!--[^\n]*?-->)[ \t]*")


def _opening_line_pattern(config: Config) -> re.Pattern[str]:
    """Build the mirror of the pattern for a line that closes a block.

    A line that opens a block and increases the indentation: a template
    block tag, or an html tag that is neither void nor self closed, with
    nothing else on the line.
    """
    return compile_pattern(
        rf"""
        [ \t]*
        (?:
            (?:{config.template_indent})
            (?:(?!%\}}|\}}\}}).)*(?:%\}}|\}}\}})
          | <(?!(?:{config.always_self_closing_html_tags})\b)
            (?:{config.indent_html_tags})\b
            (?:"[^"]*"|'[^']*'|[^>"'])*(?<!/)>
        )
        [ \t]*
        """,
        RE_FLAGS_IX,
    )


def clean_whitespace(html: str, config: Config) -> str:
    """Compress back tags that do not need to be expanded."""

    def strip_space(config: Config, html: str, match: re.Match[str]) -> str:
        """Trim the whitespace on a line that is layout rather than content.

        A line inside an ignored block keeps everything. One that starts inside a verbatim block
        but runs past its end, as in "  x  </pre> tail", opens with the
        block's own content rather than with indentation, so that
        whitespace stays; a block whose closing tag is safe to indent
        (script, style) holds none to keep. One that opens a multi-line
        ignored block, as in "<textarea>x", has verbatim content after the
        opening tag, so only its leading indentation goes and the line can
        still be re-indented.
        """
        if inside_ignored_block(config, html, match):
            return match.group()

        leading = ""
        if not is_safe_closing_tag(config, match.group()) and inside_ignored_block_span(
            config, html, match.start(), match.start(1)
        ):
            leading = match.string[match.start() : match.start(1)]

        if is_ignored_block_opening(config, match.group()):
            return leading + match.group(1) + match.group(2)

        if inside_protected_trans_block(config, html, match):
            return match.group().rstrip()

        lines = match.group(2).count("\n")
        blank_lines = "\n" * lines
        if lines > config.max_blank_lines:
            blank_lines = "\n" * max(config.max_blank_lines, 0)
        return leading + match.group(1) + blank_lines

    def strip_spaces(pattern: str, html: str) -> str:
        return compile_pattern(pattern, re.M).sub(partial(strip_space, config, html), html)

    line_contents = r"(.*?)"
    trailing_contents = r"\n \t"

    if config.preserve_blank_lines:
        line_contents = r"([^\n]*?)"
        trailing_contents = r" \t"

    if not config.preserve_leading_space:
        html = strip_spaces(rf"^[ \t]*{line_contents}([{trailing_contents}]*)$", html)

    else:
        leading_tag = r"(?:<|{%)"
        html = strip_spaces(rf"^[ \t]*({leading_tag}.*?)([{trailing_contents}]*)$", html)
        html = strip_spaces(rf"^{line_contents}([{trailing_contents}]*)$", html)

    def add_blank_line_after(config: Config, html: str, match: re.Match[str]) -> str:
        """Add a blank line after the tags, unless something rules it out.

        Tags with more on their line get none: a line break there can show as
        a space. Nor do tags that have a blank line already.
        """
        match_end = match.end()
        if not match.group().endswith("\n") or html[match_end : match_end + 1] == "\n":
            return match.group()

        if inside_ignored_block(config, html, match):
            return match.group()

        if inside_html_attribute(html, match):
            return match.group()

        next_line = match.string[match_end:].split("\n", 1)[0]
        if _CLOSING_LINE_PATTERN.match(next_line):
            return match.group()

        return match.group() + "\n"

    if config.blank_line_after_tag:
        for tag in split_option_list(config.blank_line_after_tag):
            html = compile_pattern(
                rf"((?:{{%[-+]?\s*?{tag}\b[^}}]+?[-+]?%}}\n?)+)", RE_FLAGS_IMS
            ).sub(partial(add_blank_line_after, config, html), html)

    def add_blank_line_before(
        config: Config,
        html: str,
        opening_line: re.Pattern[str],
        attach_comments: bool,  # noqa: FBT001
        match: re.Match[str],
    ) -> str:
        """Add a break before the tag, unless the line above rules it out.

        The first line of the file gets none, nor does a line inside an
        ignored block. A comment line directly above belongs to this tag,
        and if it was not swallowed into the match there is already a blank
        line above it. A previous line that opens a block gets none either,
        since that increases the indent.
        """
        start = match.start()
        if start == 0 or inside_ignored_block(config, html, match):
            return match.group()

        if inside_html_attribute(html, match):
            return match.group()

        line_start = match.string.rfind("\n", 0, start) + 1
        if match.string[line_start:start].strip():
            return match.group()

        if match.string[start - 1] == "\n":
            prev_start = match.string.rfind("\n", 0, start - 1) + 1

            if attach_comments and _COMMENT_LINE_PATTERN.fullmatch(
                match.string, prev_start, start - 1
            ):
                return match.group()

            if opening_line.fullmatch(match.string, prev_start, start - 1):
                return match.group()

        return "\n" + match.group()

    if config.blank_line_before_tag:
        comment_lines = r"(?:^[ \t]*(?:\{#[^\n]*?#\}|<!--[^\n]*?-->)[ \t]*\n)*"
        opening_line = _opening_line_pattern(config)
        for tag in split_option_list(config.blank_line_before_tag):
            attach_comments = not tag.startswith("end")
            func = partial(add_blank_line_before, config, html, opening_line, attach_comments)
            html = compile_pattern(
                rf"(?<!^\n)({comment_lines if attach_comments else ''}(?:{{%[-+]?\s*?{tag}\b[^}}]+?[-+]?%}}\n?)+)",
                RE_FLAGS_IMS,
            ).sub(func, html)

    def yaml_add_blank_line_after(html: str, match: re.Match[str]) -> str:
        """Add a blank line after yaml front matter that has none."""
        if html.startswith("\n\n", match.end()):
            return match.group()

        return match.group() + "\n"

    if not config.no_line_after_yaml:
        func = partial(yaml_add_blank_line_after, html)
        html = _YAML_FRONT_MATTER_PATTERN.sub(func, html)

    return html


def _template_block_key(tag: str, contents: str) -> tuple[str, str]:
    """Identify a template block by what it is, not by where it is.

    All whitespace is dropped: the two sides being compared differ in line
    breaks and indentation, and indenting also respaces template tags
    ("{{x}}" -> "{{ x }}"). Quotes are read as one kind, since indenting
    also rewrites the quotes of a tag's strings ("_('x')" -> '_("x")').
    """
    return tag.lower(), "".join(contents.split()).replace("'", '"')


def _authored_bodies(authored_html: str | None, html: str, config: Config) -> dict[int, str]:
    """The authored body of each simple template block, by where the block starts in html.

    Expanding replaces the whitespace in a body with line breaks, so whether
    the author wrote it across lines, or with a space at its edges, shows
    only in the authored html. Neither expanding nor indenting moves a block
    past another, so the blocks with the same tag and contents pair off in
    order.
    """
    if authored_html is None or "{%" not in authored_html:
        return {}

    pattern = compile_pattern(
        rf"""
        {{%[-+]?[ ]*?({config.optional_single_line_template_tags})\b(?:(?!\n|%}}).)*?%}}
        ([^%]*?)
        {{%[-+]?[ ]*+end\1[ ]*?%}}
        """,
        RE_FLAGS_IMX,
    )
    authored: dict[tuple[str, str], deque[str]] = {}
    for match in pattern.finditer(authored_html):
        key = _template_block_key(match.group(1), match.group(2))
        authored.setdefault(key, deque()).append(match.group(2))

    bodies: dict[int, str] = {}
    for match in pattern.finditer(html):
        same = authored.get(_template_block_key(match.group(1), match.group(2)))
        if same:
            bodies[match.start()] = same.popleft()
    return bodies


def _neighbour_after(text: str, position: int) -> _Neighbour:
    """What stands beside the block once the template has run.

    A run of whitespace is normally what renders the space beside it, but
    a tag written with jinja's "-" marker strips the run before it, so the
    run is not there at render time and cannot stand in for anything. The
    "+" marker asks for the opposite and is left alone.
    """
    end = position
    while end < len(text) and text[end] in _COLLAPSIBLE_WHITESPACE_CHARS:
        end += 1
    if end > position and _STRIPS_WHITESPACE_BEFORE.match(text, end):
        return _Neighbour.RENDERS
    return _neighbour(text[position : position + 1])


def _neighbour_before(text: str, position: int) -> _Neighbour:
    """What stands before the block once the template has run.

    The run of whitespace is gone too if the block's own tag strips it.
    """
    start = position
    while start > 0 and text[start - 1] in _COLLAPSIBLE_WHITESPACE_CHARS:
        start -= 1
    if 0 < start < position and (
        text.endswith(_STRIPS_WHITESPACE_AFTER, 0, start)
        or _STRIPS_WHITESPACE_BEFORE.match(text, position)
    ):
        return _Neighbour.RENDERS
    return _neighbour(text[position - 1 : position])


def _outlasts_template(before: str, whitespace: str, after: str) -> bool:
    """Whether a space authored between two pieces is still there once the template has run.

    A line break does not count: a block that was written with one stays on
    its lines, unless its body is blank, and there the break is layout.
    """
    return (
        bool(whitespace)
        and "\n" not in whitespace
        and not before.endswith(_STRIPS_WHITESPACE_AFTER)
        and not _STRIPS_WHITESPACE_BEFORE.match(after)
    )


def _neighbours_of_body(
    tag: str, before: _Neighbour, after: _Neighbour, *, leads: bool, trails: bool
) -> tuple[_Neighbour, _Neighbour]:
    """What stands beside the body of a template block, given what stands beside the block.

    They differ where the body is not rendered once and in place. What is
    beside the body of a `{% block %}` is in the parent template. The body
    of a loop also stands beside itself, so one of its edges has to render
    the space between two runs. `leads` and `trails` say whether the body
    has a space at its start and at its end.
    """
    if tag in _RENDERS_ELSEWHERE:
        before = _Neighbour.RENDERS if leads else before
        after = _Neighbour.RENDERS if trails else after
    elif tag == "for":
        if leads and not trails:
            before = _Neighbour.RENDERS
        elif trails and not (leads and before is _Neighbour.RENDERS):
            after = _Neighbour.RENDERS
    return before, after


def _line_around(text: str, start: int, end: int, limit: int) -> int:
    """How much of the line holding text[start:end] lies outside it.

    The text before it is the line's indentation and whatever shares the
    line, and counts as much as the text after it: the limit is on the
    line, and a line put together past it has its attributes spread on the
    next run. Neither side is read further than `limit`, which already
    rules the line out, so a long line of short tags stays linear.
    """
    window = max(start - limit, 0)
    line_start = text.rfind("\n", window, start)
    before = start - (line_start + 1 if line_start >= 0 else window)

    line_end = text.find("\n", end, end + limit)
    after = (line_end if line_end >= 0 else min(len(text), end + limit)) - end
    return before + after


def _rendered_whitespace(text: str, left: _Neighbour, right: _Neighbour) -> str:
    """Whitespace at the edge of an element's content, as it renders.

    Css collapses each run of space, tab and line break to one space, then
    drops that space where it falls against a line edge or against other
    collapsible whitespace, since the neighbour renders it instead. Whatever
    is left over is layout this formatter owns rather than content, so it
    goes. Other whitespace (e.g. u+2005) is never collapsed or dropped.

    `left` and `right` say whether the neighbour on each side renders
    that space itself.
    """
    text = _COLLAPSIBLE_WHITESPACE_PATTERN.sub(" ", text)
    if text.startswith(" ") and left is _Neighbour.COLLAPSES:
        text = text[1:]
    if text.endswith(" ") and right is _Neighbour.COLLAPSES:
        text = text[:-1]
    return text


def condense_html(html: str, config: Config, authored_html: str | None = None) -> tuple[str, bool]:
    """Put short tags back on a single line, and tell if one moved markup after it."""
    if config.preserve_leading_space:
        return html, False

    moved = False

    def note_moved(match: re.Match[str], condensed: str) -> str:
        nonlocal moved
        if not moved and condensed != match.group():
            line_end = match.string.find("\n", match.end())
            moved = bool(match.string[match.end() : line_end].strip())
        return condensed

    blank_line_after_patterns = tuple(
        compile_pattern(rf"((?:{{%[-+]?\s*?{tag}[^}}]+?[-+]?%}}\n?)+)", RE_FLAGS_IMS)
        for tag in split_option_list(config.blank_line_after_tag)
    )
    blank_line_before_patterns = tuple(
        compile_pattern(rf"((?:{{%[-+]?\s*?{tag}[^}}]+?[-+]?%}}\n?)+)", RE_FLAGS_IMS)
        for tag in split_option_list(config.blank_line_before_tag)
    )

    def condense_line(
        config: Config,
        html: str,
        match: re.Match[str],
        *,
        inline: bool,
        template: bool = False,
        edges: tuple[str, str] | None = None,
    ) -> str:
        """Put contents on a single line if below max line length.

        `inline` says whether the element shares a line box with what sits
        either side of it, so that whitespace at its edges can render. A
        block starts and ends one of its own, where css drops it.

        With content present, each side is bounded by that content, which
        never starts or ends with whitespace, so only the outer neighbour
        can render the space. With none, the tags enclose a single run and
        both neighbours are outside it.

        `edges` is the whitespace authored at the edges of a template block,
        where expanding may have put line breaks.
        """
        leading = trailing = ""
        if match.start(4) > match.end(1):
            opening_tag_start = match.end(1) - len(match.group(1).lstrip())
            end = match.end()
            before = (
                _neighbour_before(match.string, opening_tag_start)
                if inline and opening_tag_start
                else _Neighbour.COLLAPSES
            )
            after = _neighbour_after(match.string, end) if inline else _Neighbour.COLLAPSES
            content = match.group(3)
            leading_run, trailing_run = edges or (
                match.string[match.end(1) : match.start(3)],
                match.string[match.end(3) : match.start(4)],
            )
            if template:
                leads = _outlasts_template(match.group(1), leading_run, content or match.group(4))
                trails = (
                    _outlasts_template(content, trailing_run, match.group(4)) if content else leads
                )
                before, after = _neighbours_of_body(
                    match.group(2).lower(), before, after, leads=leads, trails=trails
                )
            if content:
                leading = _rendered_whitespace(leading_run, before, _neighbour(content[0]))
                trailing = _rendered_whitespace(trailing_run, _neighbour(content[-1]), after)
                # Joined to the end tag, a brace opens a variable: "{{% endif %}".
                if template and trailing_run and content.endswith("{"):
                    trailing = trailing or " "
            else:
                leading = _rendered_whitespace(leading_run, before, after)

        holds_back_multiline_content = (
            config.line_break_after_multiline_tag
            and bool(match.group(3))
            and "\n" in match.group(1).strip()
        )
        if holds_back_multiline_content:
            combined_length = config.max_line_length + 1
        else:
            # Measured from the last line of an opening tag spread over lines.
            start = match.start(1) + match.group(1).rfind("\n") + 1
            combined_length = (
                match.end(1)
                - start
                + len(leading + match.group(3) + trailing + match.group(4))
                + _line_around(match.string, start, match.end(), config.max_line_length)
            )

        # Either tag can stand in a block that the other one is outside of. A script or
        # style starts a block with its own opening tag, so that one is read with the
        # character before it.
        if (
            combined_length < config.max_line_length
            and not inside_ignored_block_span(config, html, match.start() - 1, match.start(3))
            and not inside_ignored_block_span(config, html, match.end(3), match.end())
            and if_blank_line_after_match(match.group(3))
            and if_blank_line_before_match(match.group(3))
        ):
            return match.group(1) + leading + match.group(3) + trailing + match.group(4)

        return match.group()

    def if_blank_line_after_match(html: str) -> bool:
        """Check if there should be a blank line after."""
        for pattern in blank_line_after_patterns:
            if pattern.search(html):
                return False
        return True

    def if_blank_line_before_match(html: str) -> bool:
        """Check if there should be a blank line before."""
        for pattern in blank_line_before_patterns:
            if pattern.search(html):
                return False
        return True

    def condense_html_line(config: Config, html: str, match: re.Match[str]) -> str:
        condensed = condense_line(
            config, html, match, inline=match.group(2).lower() in HTML_INLINE_ELEMENTS
        )
        if condensed == match.group() or match.group(2).lower() not in _RAW_TEXT_ELEMENTS:
            return condensed

        # The opening tag of a script or style starts a block left as
        # written, so indenting did not spread its attributes. Joined to its
        # closing tag it no longer does, and the next run would spread them.
        opening = match.group(1)
        tokens = tokenize_tags(opening)
        token = next(tokens, None)
        if token is None or "\n" in opening:
            return condensed
        line_start = match.string.rfind("\n", 0, match.start()) + 1
        spread = format_attributes(config, opening, token, match.string[line_start : match.start()])
        return spread + condensed[len(opening) :]

    def func(match: re.Match[str]) -> str:
        return note_moved(match, condense_html_line(config, html, match))

    html_line_pattern = compile_pattern(
        rf"(<({config.optional_single_line_html_tags})\b{TAG_ATTRIBUTES}>)\s*+([^<\n]*?)\s*+(</(\2)>)",
        RE_FLAGS_IMSX,
    )
    html = html_line_pattern.sub(func, html)

    authored_bodies = _authored_bodies(authored_html, html, config)

    def condense_template_line(config: Config, html: str, match: re.Match[str]) -> str:
        """Put a short template block back on one line.

        A block the author wrote across lines stays spread. A template block lays out no box of
        its own, so its body runs on with the text either side and whitespace at its edges renders.

        Whitespace alone in a `{% capture %}` is a value, such as the line
        break a text is split at, so it stays as written.
        """
        if inside_html_attribute(html, match):
            return match.group()

        content = match.group(3)
        body = authored_bodies.get(match.end(1) - len(match.group(1).lstrip()))
        if body is not None and "\n" in body and body.strip():
            return match.group()

        runs = (
            match.string[match.end(1) : match.start(3)]
            + (match.string[match.end(3) : match.start(4)])
        )
        edges = None
        # Other whitespace, such as a no-break space, is content in the edges.
        if body is not None and not runs.strip(COLLAPSIBLE_WHITESPACE):
            after_start = body.lstrip(COLLAPSIBLE_WHITESPACE)
            edges = (
                body[: len(body) - len(after_start)],
                after_start[len(after_start.rstrip(COLLAPSIBLE_WHITESPACE)) :],
            )

        if (
            match.group(2).lower() == "capture"
            and not content
            and not inside_ignored_block(config, html, match)
        ):
            return match.group(1) + (edges[0] if edges else runs) + match.group(4)

        return condense_line(config, html, match, inline=True, template=True, edges=edges)

    condensed = compile_pattern(
        rf"((?:\s|^){{%[-+]?[ ]*?({config.optional_single_line_template_tags})\b(?:(?!\n|%}}).)*?%}})\s*+([^%\n]*?)\s*+({{%[-+]?[ ]++end(\2)[ ]*?%}})",
        RE_FLAGS_IMX,
    ).sub(lambda match: note_moved(match, condense_template_line(config, html, match)), html)
    if condensed == html:
        return html, moved

    def condense_html_around_template_line(match: re.Match[str]) -> str:
        """Join an element to the template block that was just put on one line.

        Only where the line of the block has rendered text too, in the element
        or right after it, as in "{% endif %}</p>text". Expanding leaves such a
        line as written, so the element fits a line now. Any other element has
        its closing tag on a line of its own and stays spread.
        """
        if "\n" in match.string[match.end(3) : match.start(4)] and not has_rendered_text(
            match.group(3)
        ):
            return match.group()
        return note_moved(match, condense_html_line(config, condensed, match))

    return html_line_pattern.sub(condense_html_around_template_line, condensed), moved
