"""djLint add indentation to html."""

from __future__ import annotations

import ast
import io
import sys
from bisect import bisect_right
from dataclasses import dataclass
from functools import cache, lru_cache, partial
from typing import TYPE_CHECKING, final

import json5 as json
import regex as re
from json5.lib import QuoteStyle

from djlint.const import (
    COLLAPSIBLE_WHITESPACE,
    HTML_RAW_TEXT_ELEMENTS,
    HTML_TAG_NAMES,
    HTML_VOID_ELEMENTS,
    TEMPLATE_TAG_NAME,
    TEMPLATE_TAGS_WITH_QUOTED_ARGUMENTS,
    TEMPLATE_TAGS_WITH_QUOTED_CONDITIONS,
)
from djlint.formatter.attributes import format_attributes
from djlint.formatter.class_attributes import (
    VERBATIM_ATTRIBUTE_NEWLINE,
    multiline_template_tag_spans,
    restore_template_string_newlines,
)
from djlint.formatter.tokenizer import tokenize_tags
from djlint.helpers import (
    RE_FLAGS_IMSX,
    RE_FLAGS_IMX,
    RE_FLAGS_IS,
    RE_FLAGS_IX,
    IgnoredBlockOpening,
    enclosing_attribute_quote,
    ignored_block_kind,
    ignored_block_opening,
    inside_html_attribute,
    inside_ignored_block,
    inside_ignored_linter_block,
    is_safe_closing_tag,
)
from djlint.patterns import compile_pattern

if sys.version_info >= (3, 13):  # pragma: >=3.13 cover
    from typing import NamedTuple
else:  # pragma: <3.13 cover
    from typing_extensions import NamedTuple

if TYPE_CHECKING:
    from typing import Final

    from djlint.helpers import IgnoredBlockKind
    from djlint.settings import Config


_QUOTE_STYLES: Final = {"double": QuoteStyle.PREFER_DOUBLE, "single": QuoteStyle.PREFER_SINGLE}
_QUOTE_CHARACTERS: Final = {"double": '"', "single": "'"}
_ESCAPE: Final = "\\"
# A backslash before anything but a quote, another backslash or a line break is
# held behind this character while its string is laid out, so its escape stays as
# written: what "\d", "\v" or "\u00e9" stands for depends on the template language.
# The character is one that neither json.dumps() nor repr() escapes.
_HELD_BACKSLASH: Final = "\u29f7"
_BARE_KEY_PATTERN: Final = compile_pattern(r"[{,]\s*+[^\W\d]\w*+\s*+:")
_BARE_CONSTANT_KEY_PATTERN: Final = compile_pattern(r"[{,]\s*+(?:None|True|False)\s*+:")
_KEPT_ESCAPE_PATTERN: Final = compile_pattern(r"""(?<!\\)(?:\\\\)*+\K\\(?=[^\\"'\n])""")
# The raw text elements whose bodies --format-js and --format-css lay out.
_RAW_TEXT_OPENINGS_SPREAD: Final = frozenset(("script", "style"))

# A tag left open ends at the next opener, as for the multiline patterns below,
# so a run of unclosed ones is read once rather than each to the end of the
# file; a pattern starting with indentation reads each run of it from its
# start only.
_QUOTED_ARGUMENT_TAG_PATTERN: Final = compile_pattern(
    rf"\{{%[-+]?[ \t]*(?:{TEMPLATE_TAGS_WITH_QUOTED_ARGUMENTS}"
    rf"|{TEMPLATE_TAGS_WITH_QUOTED_CONDITIONS})\b"
    r"(?:(?![-+]?%\}|\{%).)*+[-+]?%\}",
    RE_FLAGS_IS,
)
_TAG_STRING_PATTERN: Final = compile_pattern(r"\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*'", RE_FLAGS_IS)

_TAG_SPACING_PATTERN: Final = compile_pattern(r"({%[-+]?)[ ]*?(\w(?:(?!%}).)*?)[ ]*?([-+]?%})")
# The braces of a dict in the tag are read in pairs, so that the "}}" of a nested
# one does not end the tag; the strings hold no braces by then. Three levels are
# the limit, which keeps a run of unclosed ones linear.
_BRACES: Final = r"\{(?![{%#])(?:[^{}\n]|\{(?:[^{}\n]|\{[^{}\n]*+\})*+\})*+\}"
_INTERPOLATION_SPACING_PATTERN: Final = compile_pattern(
    rf"({{{{)[ ]*?(\w(?:{_BRACES}|(?!}}}}).)*?)[ ]*?(\+?-?}}}})"
)
# Indentation after a preserved attribute line break is the author's layout,
# not padding inside the tag, so it is held whole rather than collapsed.
_EXTRA_TAG_WHITESPACE_PATTERN: Final = compile_pattern(
    r"(\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*'"
    rf"|{re.escape(VERBATIM_ATTRIBUTE_NEWLINE)}[ \t]*)|[ \t]{{2,}}"
)
_HANDLEBARS_BLOCK_END_PATTERN: Final = compile_pattern(r"({{#(?:each|if)(?:(?!}}).)+?[^ ])(}})")
_SET_CLOSE_PATTERN: Final = compile_pattern(r"^(?!.*\{\%).*%\}.*$", RE_FLAGS_IMX)
_TAG_CLOSE_START_PATTERN: Final = compile_pattern(r"[ \t]*[-+]?%}")
_SINGLE_LINE_TEMPLATE_TAG_PATTERN: Final = compile_pattern(
    r"^\s*\{%[-+]?(?:(?!%}).)*%}\s*$", RE_FLAGS_IMSX
)
_SET_OPEN_PATTERN: Final = compile_pattern(r"^([ ]*{%[ ]*?set)(?!.*%}).*$", RE_FLAGS_IMX)
# Some opener is left unclosed exactly when the last one is, so each is only
# read up to the next, which keeps a line of unclosed ones to one pass.
_MULTILINE_TAG_OPEN_PATTERN: Final = compile_pattern(r"(?:\{\{|\{%)(?:(?!\}\}|%\}|\{\{|\{%).)*$")
_MULTILINE_TAG_CLOSE_PATTERN: Final = compile_pattern(r"^(?:(?!\{\{|\{%).)*?(?:\}\}|%\})")
_TEMPLATE_NAMED_CLOSING_TAG_PATTERN: Final = compile_pattern(
    r"</(?:\{\{(?:(?!\}\}).)*\}\}|\$\{[^{}]*\})>$"
)
_LEADING_CLOSE_BRACKET_PATTERN: Final = compile_pattern(r"[ ]*[)\]}]")
_TEXTAREA_CLOSE_PATTERN: Final = compile_pattern(r"^\s*</textarea\b", RE_FLAGS_IX)
_LINE_TEMPLATE_TAG_PATTERN: Final = compile_pattern(
    r"\{\{(?:(?!\}\}|\{\{).)*\}\}|\{%(?:(?!%\}|\{%).)*%\}|\$\{[^{}]*\}"
)
# A tag or a comment ends at its first closing delimiter, whatever it holds, and
# one without any goes on past the line, which keeps a line of unclosed ones to
# one pass. In Handlebars and Go a string may hold the delimiter.
_TEMPLATE_TAG_OR_COMMENT_PATTERN: Final = compile_pattern(
    r"\{#.*?(?:#\}|$)|\{%.*?(?:%\}|$)|\{\{.*?(?:\}\}|$)"
)
_HANDLEBARS_OR_GOLANG_TAG_PATTERN: Final = compile_pattern(
    r"\{\{~?!--.*?(?:--~?\}\}|$)|\{\{~?!.*?(?:\}\}|$)|\{\{-?\s*/\*.*?(?:\*/\s*-?\}\}|$)"
    r"|\{\{(?:\"(?:\\.|[^\"\\])*+\"|'(?:\\.|[^'\\])*+'|(?!\}\}).)*+(?:\}\}|$)"
)
_SET_CONTENT_PATTERN: Final = compile_pattern(
    r"""
    (?<![ ])([ ]*+)       # 1: leading indentation, read from its start
    ({%[-+]?)                # 2: tag open
    [ ]*(set)[ ]+?        # 3: the set keyword
    ((?:(?![-+]?%}|{%).)*+)  # 4: assignment contents
    ([-+]?%})                # 5: tag close
    """,
    RE_FLAGS_IMSX,
)
_FUNCTION_CONTENT_PATTERN: Final = compile_pattern(
    r"""
    (?<![ ])(?P<indent>[ ]*+)
    (?P<open>{{-?\+?)
    [ ]*?
    (?P<name>(?:(?!}}|{{).)*?\w)
    (?P<paren>
      \(
      (?:
        # a string, which only a keyword may touch: it's
        (?:(?<!\w)|(?<=\b(?:and|else|if|in|matches|not|or|with)))
        (?:
          \"(?:(?!{{)(?:\\(?!{{).|[^\"\\]))*+\"
          |'(?:(?!{{)(?:\\(?!{{).|[^'\\]))*+'
        )
        |(?:(?!{{)(?:\\[\"']|[^()\"']))++
        |[\"']           # a quote that starts no string
        |(?&paren)
      )*+
      \)
    )
    (?P<index>(?:\[[^\]]*?\]|\.[^\s]+))?
    (?P<gap>[ ]*)
    (?P<close>(?:(?!}}|{{).)*?-?\+?}})
    """,
    RE_FLAGS_IMSX,
)

# A template tag, a comment, or a tag of the markup, with the group set if its
# line ends in it. Another opener ends the search for the end of a template tag, so a run of
# them that are never closed is read once.
_TEMPLATE_TAG_ON_LINE: Final = r"\{\{(?:(?!\}\}|\{\{)[^\n])*+\}\}|\{%(?:(?!%\}|\{%)[^\n])*+%\}|\{\#(?:(?!\#\}|\{\#)[^\n])*+\#\}"
_TAG_ON_LINE_PATTERN: Final = compile_pattern(
    rf"""
    {_TEMPLATE_TAG_ON_LINE}
    |<!--(?:(?!-->|<!--)[^\n])*+-->
    |<[a-z]
    (?:{_TEMPLATE_TAG_ON_LINE}|"[^"\n]*"|'[^'\n]*'|[^<>"'\n])*+
    (?:["'][^\n]*+)?      # a value that goes on after the line
    (?P<left_open>$)?
    """,
    RE_FLAGS_IMX,
)


def _blank_quotes(match: re.Match[str]) -> str:
    return match.group().replace('"', "_").replace("'", "_")


def _without_template_quotes(line: str) -> str:
    """The line with the quotes inside its template tags blanked out.

    The pattern for a tag on one line reads an attribute value as quote to
    quote, so the value of `value="{{ _("it's") }}"` ended at the quote
    inside the tag, and the apostrophe opened another that never closed.
    """
    if ("{{" not in line and "{%" not in line and "${" not in line) or (
        '"' not in line and "'" not in line
    ):
        return line
    return _LINE_TEMPLATE_TAG_PATTERN.sub(_blank_quotes, line)


def _line_indent(html: str, position: int) -> str:
    """The spaces that start the line of a position."""
    line = html[html.rfind("\n", 0, position) + 1 : position]
    return line[: len(line) - len(line.lstrip(" "))]


def _offset(line_offsets: list[int], position: tuple[int, int]) -> int:
    row, column = position
    return line_offsets[row - 1] + column


def _line_brackets(line: str, quote: str) -> tuple[int, int, int, str]:
    """Read the brackets of one line of a template tag's value.

    Returns how many closing brackets the line starts with, how much it changes
    the bracket depth, the lowest depth it reaches, whose negative is how many
    brackets of earlier lines it closes, and the quote still open at its end. A
    bracket inside a quoted string counts for nothing, also when the string
    began on an earlier line, whose open quote is passed in.
    """
    leading = depth = lowest = 0
    at_start = not quote
    escaped = False
    for char in line:
        if quote:
            if escaped:
                escaped = False
            elif char == _ESCAPE:
                escaped = True
            elif char == quote:
                quote = ""
        elif char in "\"'":
            quote = char
            at_start = False
        elif char in "([{":
            depth += 1
            at_start = False
        elif char in ")]}":
            depth -= 1
            lowest = min(lowest, depth)
            if at_start:
                leading += 1
        elif not char.isspace():
            at_start = False
    return leading, depth, lowest, quote


def _has_outer_parentheses(contents: str) -> bool:
    """Whether one pair of parentheses encloses the whole value."""
    value = contents.strip()
    if not (value.startswith("(") and value.endswith(")")):
        return False
    # In (1, 2), (3, 4) the first pair closes before the end.
    _, _, lowest, _ = _line_brackets(value[1:-1], "")
    return lowest == 0


def _load_json(config: Config, source: str) -> object:
    """Read the source as json.

    Raises ValueError also when json reads it, but as something else than the template
    engine does. A bare key is a string there, and a `//` starts a comment. In Jinja
    `{a: 1}` has the value of `a` for its key, `None` is no string in any language that
    has it, and `//` divides.
    """
    code = _TAG_STRING_PATTERN.sub('""', source)
    bare_key = _BARE_KEY_PATTERN if config.profile == "jinja" else _BARE_CONSTANT_KEY_PATTERN
    if "//" in code or bare_key.search(code):
        msg = "Json reads it as something else"
        raise ValueError(msg)
    return json.loads(source)


def _hold_backslashes(contents: str) -> str:
    """Hold the backslashes of the escapes that stay as written."""
    return _KEPT_ESCAPE_PATTERN.sub(_HELD_BACKSLASH, contents)


def _restore_backslashes(contents: str) -> str:
    """Put the held backslashes back.

    Raises ValueError when one is followed by an escape, as that of a tab: it
    would escape the backslash of that escape instead.
    """
    if _HELD_BACKSLASH + _ESCAPE in contents:
        msg = "A held backslash is followed by an escape"
        raise ValueError(msg)
    return contents.replace(_HELD_BACKSLASH, _ESCAPE)


def _with_strings_of(source: str, layout: str) -> str | None:
    """The layout of a literal with its strings as the source writes them.

    None if the two hold a different number of strings, as when a dict repeats
    a key.
    """
    strings = _TAG_STRING_PATTERN.findall(source)
    if len(_TAG_STRING_PATTERN.findall(layout)) != len(strings):
        return None
    remaining = iter(strings)
    return _TAG_STRING_PATTERN.sub(lambda _match: next(remaining), layout)


def _string_quotes(config: Config, html: str, start: int, contents: str) -> QuoteStyle:
    """The quotes for the strings of the tag at start.

    In an attribute they must not be the attribute's own, which would end it
    in Vue and Angular. Contents that hold that quote already are read by the
    template engine first, and only jinja's are known to be free to requote:
    in Go, `'a'` is no string.
    """
    outer = enclosing_attribute_quote(html, start)
    if outer is None or (config.profile != "jinja" and outer in contents):
        return _QUOTE_STYLES[config.quote_style]
    return QuoteStyle.ALWAYS_SINGLE if outer == '"' else QuoteStyle.ALWAYS_DOUBLE


def _format_string_token(token_value: str, quote_style: QuoteStyle) -> str:
    try:
        value = ast.literal_eval(_hold_backslashes(token_value))
        if not isinstance(value, str):
            return token_value

        return _restore_backslashes(json.dumps(value, ensure_ascii=False, quote_style=quote_style))
    except (SyntaxError, ValueError):
        return token_value


def _format_string_tokens(contents: str, quote_style: QuoteStyle) -> str:
    import tokenize  # noqa: PLC0415

    try:
        tokens = tuple(tokenize.generate_tokens(io.StringIO(contents).readline))
    except (IndentationError, tokenize.TokenError):
        return contents

    line_offsets = [0]
    for line in io.StringIO(contents):
        line_offsets.append(line_offsets[-1] + len(line))

    replacements: list[tuple[int, int, str]] = []

    for token in tokens:
        if token.type != tokenize.STRING:
            continue

        replacements.append((
            _offset(line_offsets, token.start),
            _offset(line_offsets, token.end),
            _format_string_token(token.string, quote_style),
        ))

    if not replacements:
        return contents

    formatted: list[str] = []
    last_offset = 0

    for start, end, value in replacements:
        formatted.extend((contents[last_offset:start], value))
        last_offset = end

    formatted.append(contents[last_offset:])
    return "".join(formatted)


@final
class _IndentPatterns(NamedTuple):
    """The patterns indenting builds out of the configuration."""

    ignored_inline_start: re.Pattern[str]
    single_line_tag: re.Pattern[str]
    tag_unindent: re.Pattern[str]
    inline_slt_no_attrs: re.Pattern[str]
    inline_slt_attrs: re.Pattern[str]
    tag_unindent_line: re.Pattern[str]
    tag_indent: re.Pattern[str]
    custom_html: re.Pattern[str] | None
    prefixed_template_tag_indent: re.Pattern[str]


@lru_cache(maxsize=4)
def _indent_patterns(config: Config) -> _IndentPatterns:
    """Build the indenting patterns a configuration calls for.

    Every one of them is settled by the configuration alone, so building
    and looking them up once per file only asked the regex cache the same
    long questions over again.
    """
    slt_html = config.indent_html_tags
    always_self_closing_html = config.always_self_closing_html_tags
    slt_template = config.single_line_template_tags
    ignored_inline_start_pattern = compile_pattern(
        rf"^\s*?(?:{config.ignored_inline_blocks})", RE_FLAGS_IMX
    )
    golang_slt = (
        r"(?:\{\{-?[ ]*?(?:if|range|with|block|define)\b(?:(?!\}\}).)*?\}\})"
        r"(?:.*?)(?:\{\{-?[ ]*?end[ ]*?-?\}\})"
        if config.profile == "golang"
        else r"(?!x)x"
    )
    ignore_blocks_guard = f"(?!{config.ignore_blocks})" if config.ignore_blocks else ""
    # `{% #card %}` ends with `{% /card %}`, so no `end` and name can pair them.
    hash_slt = "".join(
        rf"""|(?:{{%[-+]?[ ]*?{ignore_blocks_guard}\#{name[1:]}(?:(?!%}}).)*?%}})(?:.*?)(?:{{%[-+]?[ ]*?{name}(?:(?!%}}).)*?%}})"""
        for name in config.custom_blocks.split("|")
        if name.startswith("/")
    )
    single_line_tag_pattern = compile_pattern(
        rf"""^(?:[^<\s].*?)? # start of a line, optionally with some text
                    (?:
                        <({slt_html})(?:(?:>|\b[^>]+?>)(?:.*?)(?:</(?:\1)>)|\b(?:[^>"']|"[^"]*"|'[^']*')*?\/>) # <span stuff-or-not>stuff</span> or <img stuff /> >>> match 1
                        |(?:<(?:{always_self_closing_html})\b(?:[^>"']|"[^"]*"|'[^']*')*?/?>) # <img stuff />
                        |(?:<(?:{TEMPLATE_TAG_NAME})(?:>|(?:[^>"']|"[^"]*"|'[^']*')*?>)(?:.*?)</(?:{TEMPLATE_TAG_NAME})>) # <{{ tag }}>stuff</{{ tag }}>
                        |(?:{{%[-+]?[ ]*?({slt_template})\b(?:(?!%}}).)*?%}})(?:.*?)(?:{{%[-+]?[ ]*?end(?:\2)\b(?:(?!%}}).)*?%}}) # >>> match 2
                        |{golang_slt}{hash_slt}
                        |{config.ignored_inline_blocks}
                    )[ \t]*?
                    (?:
                    .* # anything, holding any number of tags
                    (?: # followed by another slt, the last of the line
                        <({slt_html})(?:(?:>|\b[^>]+?>)(?:.*?)(?:</(?:\3)>)|\b(?:[^>"']|"[^"]*"|'[^']*')*?\/>) # <span stuff-or-not>stuff</span> or <img stuff /> >>> match 3
                       |(?:<(?:{always_self_closing_html})\b(?:[^>"']|"[^"]*"|'[^']*')*?/?>) # <img stuff />
                       |(?:{{%[-+]?[ ]*?({slt_template})\b(?:(?!%}}).)*?%}})(?:.*?)(?:{{%[-+]?[ ]*?end(?:\4)\b(?:(?!%}}).)*?%}}) # >>> match 4
                       |{golang_slt}{hash_slt}
                       |{config.ignored_inline_blocks}
                    )[ \t]*?
                    )? # optional of course. Repeated, it would match no more lines,
                    # but try every way to split one that fails.
                    [^<]*?$ # with no other tags following until end of line
                """,
        RE_FLAGS_IMX,
    )
    tag_unindent_pattern = compile_pattern(config.tag_unindent, RE_FLAGS_IMX)
    inline_slt_no_attrs_pattern = compile_pattern(rf"(^<({slt_html})>)(.*?)(</(\2)>)", RE_FLAGS_IMX)
    inline_slt_attrs_pattern = compile_pattern(
        rf"(^<({slt_html})\b[^>]+?>)(.*?)(</(\2)>)", RE_FLAGS_IMX
    )
    tag_unindent_line_pattern = compile_pattern(rf"^(?:{config.tag_unindent_line})", RE_FLAGS_IMX)
    tag_indent_pattern = compile_pattern(r"^(?:" + str(config.tag_indent) + r")", RE_FLAGS_IMX)
    custom_html_pattern = (
        compile_pattern(rf"^(?:{config.custom_html})$", RE_FLAGS_IX) if config.custom_html else None
    )
    prefixed_template_tag_indent_pattern = compile_pattern(
        rf"^[\(\[](?:{config.template_indent})", RE_FLAGS_IMX
    )

    return _IndentPatterns(
        ignored_inline_start=ignored_inline_start_pattern,
        single_line_tag=single_line_tag_pattern,
        tag_unindent=tag_unindent_pattern,
        inline_slt_no_attrs=inline_slt_no_attrs_pattern,
        inline_slt_attrs=inline_slt_attrs_pattern,
        tag_unindent_line=tag_unindent_line_pattern,
        tag_indent=tag_indent_pattern,
        custom_html=custom_html_pattern,
        prefixed_template_tag_indent=prefixed_template_tag_indent_pattern,
    )


@dataclass(slots=True)
class _TemplateBlock:
    """An open template block, and how the lines in it are indented."""

    # The level of the line that opens it, and the one its lines start at.
    level: int
    inner_level: int
    # How far off `inner_level` each branch ended, None before the first one.
    branch_delta: int | None = None
    consistent: bool = True


def indent_html(rawcode: str, config: Config) -> tuple[str, bool]:
    """Indent raw code.

    `template_block_stack` holds every open template block. Closing one
    restores the level of its opening tag, so html tags left unclosed inside
    it, such as a conditionally rendered wrapper, do not leak indentation to
    the siblings that follow. Only a block that opens its line indents what
    is in it: one opened after text, as in `Dog{% if many %}`, does not.

    `open_html_indents` holds one entry per html tag left open by an earlier
    line, saying whether closing it gives an indent level back. A line is
    only indented when it starts with the opening tag, so a tag opened after
    text on its line owes nothing. A close with nothing to pair against,
    from a tag opened before this file or from unbalanced markup, dedents
    all the same.

    A line closing more tags than it opens still owes a dedent, whatever
    whole tag happens to end it, as in "</b><small></small>". A branch tag
    such as `{% else %}` or `{% elif %}` instead aligns with its block,
    whatever html the rest of its line closes.

    A line starting with a template block it leaves open indents what
    follows, even when the rest of it looks like a single-line tag, as in
    `{% call modal("<b>" ~ n ~ "</b>") %}` or `{% if a %}<b>x</b>`.

    Markup written after the end of a verbatim block, as in
    "</pre> <span>x", is real markup: the line was skipped as raw, so what
    it leaves open is tracked once the block ends, or the tags closing it
    later take levels from tags opened before the block.
    """
    if config.profile not in {"handlebars", "golang"}:

        def fix_tag_spacing(html: str, match: re.Match[str]) -> str:
            """Respace a template tag, before line lengths are measured.

            The contents of `{% verbatim %}` and `{% raw %}` render
            literally, so only the tag edges are normalized there. Runs of
            whitespace outside a string literal collapse to one (T032).
            """
            if inside_ignored_block(config, html, match):
                return match.group()

            content = match.group(2)
            if not inside_ignored_linter_block(config, html, match):
                content = _EXTRA_TAG_WHITESPACE_PATTERN.sub(
                    lambda m: m.group(1) or " ", content
                ).strip()
            # The indentation of a line the tag closes on, after a preserved
            # line break, is held whole like that of any other such line.
            closing_gap = " "
            if content.endswith(VERBATIM_ATTRIBUTE_NEWLINE):
                closing_gap = html[match.end(2) : match.start(3)]
            return f"{match.group(1)} {content}{closing_gap}{match.group(3)}"

        rawcode = _TAG_SPACING_PATTERN.sub(partial(fix_tag_spacing, rawcode), rawcode)

        rawcode = _INTERPOLATION_SPACING_PATTERN.sub(partial(fix_tag_spacing, rawcode), rawcode)

        def fix_tag_quotes(html: str, match: re.Match[str]) -> str:
            """Rewrite a tag's quoted arguments to the configured quote.

            This is what T002 asks for, so the rule stays fixable by
            running the formatter, and a condition is covered too, so one
            file does not spell the same string both ways. A string is
            left alone when it holds the quote it would be rewritten to,
            and so is a tag written inside an html attribute, where the
            attribute's own quotes decide. A quote escaped inside the
            string loses its backslash, the delimiter it hid from having
            gone.

            The contents of `{% verbatim %}` and `{% raw %}` are shown as
            they are written, so a tag quoted inside one is text on the
            page rather than a tag to normalize.
            """
            if (
                inside_ignored_block(config, html, match)
                or inside_ignored_linter_block(config, html, match)
                or inside_html_attribute(html, match)
            ):
                return match.group()

            wanted = _QUOTE_CHARACTERS[config.quote_style]

            def requote(string: re.Match[str]) -> str:
                text = string.group()
                quote, body = text[0], text[1:-1]
                if quote == wanted or wanted in body:
                    return text
                unescaped = body.replace(_ESCAPE + quote, quote)
                return f"{wanted}{unescaped}{wanted}"

            return _TAG_STRING_PATTERN.sub(requote, match.group())

        rawcode = _QUOTED_ARGUMENT_TAG_PATTERN.sub(partial(fix_tag_quotes, rawcode), rawcode)

    elif config.profile == "handlebars":

        def fix_handlebars_template_tags(html: str, match: re.Match[str]) -> str:
            if inside_ignored_block(config, html, match):
                return match.group()

            return f"{match.group(1)} {match.group(2)}"

        rawcode = _HANDLEBARS_BLOCK_END_PATTERN.sub(
            partial(fix_handlebars_template_tags, rawcode), rawcode
        )

    rawcode_flat_list = rawcode.split("\n")

    # A line inside a template tag written across lines holds template code,
    # where `"<a href='x'>"` is a string: spreading its attributes put line
    # breaks into the string, a syntax error in mako. The markup may still
    # render, as with `{{ "<b>"|safe }}` or mako's `HTML()`, so its tags are
    # still counted for indentation. Each such line maps to where markup may
    # start on it, -1 for none, as on a line the tag covers.
    markup_starts: dict[int, int] = {}
    # The lines after the first of a tag that opens an ignored block, as a filter block.
    # That block keeps its whitespace up to here, so the old indentation of these lines
    # still has to go. The last one maps to the kind of the block.
    ignored_block_tag_lines: dict[int, IgnoredBlockKind | None] = {}
    # The last lines of those whose first line counts as opening a template block.
    ignored_template_block_lines: set[int] = set()
    tag_spans = multiline_template_tag_spans(rawcode)
    if tag_spans:
        line_starts = [0]
        for line in rawcode_flat_list[:-1]:
            line_starts.append(line_starts[-1] + len(line) + 1)
        for span_start, span_end in tag_spans:
            first = bisect_right(line_starts, span_start) - 1
            last = bisect_right(line_starts, span_end - 1) - 1
            for line_index in range(first + 1, last):
                markup_starts[line_index] = -1
            markup_starts[last] = span_end - line_starts[last]
            if kind := ignored_block_kind(config, rawcode[span_start:span_end]):
                ignored_block_tag_lines.update(dict.fromkeys(range(first + 1, last)))
                ignored_block_tag_lines[last] = kind
                if config.template_indent_imx_pattern.match(rawcode, span_start):
                    ignored_template_block_lines.add(last)

    indent = config.indent

    beautified_lines: list[str] = []
    indent_level = 0
    in_set_tag = False
    # The level of the line that opened the set tag, which its closing line returns to
    # however many brackets the lines between left open.
    set_tag_level = 0
    # The quote of a string in the set tag's value that a line left open.
    set_quote = ""
    in_multiline_tag = False
    multiline_tag_level = 0
    multiline_tag_is_block = False
    multiline_tag_opens_line = False
    # For each bracket the multiline tag's value has open, the level of the line that
    # opened it, and the quote of a string a line left open.
    multiline_brackets: list[int] = []
    multiline_quote = ""
    # The ignored block the line starts in, and how many of its kind are open
    # inside it.
    open_block: IgnoredBlockKind | None = None
    open_block_depth = 0
    in_open_block_comment = False

    template_block_stack: list[_TemplateBlock] = []

    open_html_indents: list[bool] = []

    patterns = _indent_patterns(config)
    ignored_inline_start_pattern = patterns.ignored_inline_start
    single_line_tag_pattern = patterns.single_line_tag
    tag_unindent_pattern = patterns.tag_unindent
    inline_slt_no_attrs_pattern = patterns.inline_slt_no_attrs
    inline_slt_attrs_pattern = patterns.inline_slt_attrs
    tag_unindent_line_pattern = patterns.tag_unindent_line
    tag_indent_pattern = patterns.tag_indent
    custom_html_pattern = patterns.custom_html
    prefixed_template_tag_indent_pattern = patterns.prefixed_template_tag_indent
    template_indent_pattern = config.template_indent_imx_pattern
    template_unindent_pattern = config.template_unindent_imx_pattern

    def is_html_tag(name: str) -> bool:
        return name.lower() in HTML_TAG_NAMES or bool(
            custom_html_pattern and custom_html_pattern.match(name)
        )

    def format_html_attributes(value: str, before: str = "") -> str:
        """Spread the attributes of the tags in value, which follows before."""
        output: list[str] = [before]
        previous_end = 0
        for token in tokenize_tags(value):
            if token.closing or token.declaration or not is_html_tag(token.name):
                continue
            leading_start = token.start
            while leading_start and value[leading_start - 1] in " \t":
                leading_start -= 1
            written = "".join(output) + value[previous_end : token.start]
            replacement = format_attributes(
                config, value, token, written[written.rfind("\n") + 1 :]
            )
            replacement_start = (
                token.start if replacement == value[token.start : token.end] else leading_start
            )
            output.extend((value[previous_end:replacement_start], replacement))
            previous_end = token.end
        output.append(value[previous_end:])
        return "".join(output)

    def format_ignored_block_opening(line: str, start: int) -> str:
        """Spread the attributes of a line up to the ignored block at start.

        The body of a script or a style is left as written, but its opening
        tag is markup like any other. Left alone, a long one stayed on one
        line while its body was written on lines of its own, and was spread
        once the body was joined to it, so formatting it again changed it.
        """
        token = next((token for token in tokenize_tags(line) if token.start >= start), None)
        end = start
        if (
            token
            and token.start == start
            and not token.closing
            and token.name.lower() in _RAW_TEXT_OPENINGS_SPREAD
        ):
            end = token.end
        return format_html_attributes(line[:end]) + line[end:]

    @cache
    def starts_unclosed_html_tag(item: str) -> bool:
        stripped_item = item.lstrip()
        tokens = tokenize_tags(stripped_item)
        opening = next(tokens, None)
        if (
            opening is None
            or opening.start != 0
            or opening.closing
            or opening.declaration
            or opening.self_closing
            or opening.name.lower() in HTML_VOID_ELEMENTS
        ):
            return False

        tag = opening.name.lower()
        depth = 1
        for token in tokens:
            if token.name.lower() != tag:
                continue
            if token.closing:
                depth -= 1
            elif not token.self_closing and token.name.lower() not in HTML_VOID_ELEMENTS:
                depth += 1

        return depth > 0

    def formatted_item(item: str) -> str:
        return item.lstrip() if config.preserve_leading_space else item

    def output_ends_with(suffixes: tuple[str, ...]) -> bool:
        for written in reversed(beautified_lines):
            stripped = written.rstrip()
            if stripped:
                return stripped.endswith(suffixes)
        return False

    def scan_html_tags(text: str) -> tuple[int, int]:
        """Count tags left open, and closes of tags opened before this.

        A raw text element holds text, so a "<" inside it opens no tag and
        only its own end tag leaves the element.
        """
        opened = 0
        unclosed_closes = 0
        raw_text_element = ""
        for token in tokenize_tags(text):
            name = token.name.lower()
            if raw_text_element:
                if not (token.closing and name == raw_text_element):
                    continue
                raw_text_element = ""
            elif not token.closing and not token.self_closing and name in HTML_RAW_TEXT_ELEMENTS:
                raw_text_element = name
            if token.self_closing:
                continue
            if name in HTML_VOID_ELEMENTS or not is_html_tag(name):
                continue
            if not token.closing:
                opened += 1
            elif opened:
                opened -= 1
            else:
                unclosed_closes += 1
        return opened, unclosed_closes

    def close_template_block(level: int) -> int:
        """Pop the innermost template block, and return the level after it."""
        block = template_block_stack.pop()
        delta = level - block.inner_level
        target = block.level
        if block.consistent and block.branch_delta == delta:
            target += delta
        return min(max(level - block.inner_level + block.level, 0), max(target, 0))

    def open_template_block(level: int, *, opens_line: bool = True) -> int:
        """Push a template block, and return the level of the lines in it.

        They are a level in, unless the block is opened after something else
        on its line, as in `text {% if x %}`.
        """
        inner_level = level + 1 if opens_line else level
        template_block_stack.append(_TemplateBlock(level, inner_level))
        return inner_level

    def template_blocks(text: str, start: int = 0) -> tuple[int, list[int]]:
        """Count the blocks the text closes but does not open, and find those it leaves open.

        A tag inside a string or a comment, as in `{{ "{% endif %}" }}` or
        `{# {% endif %} #}`, is only text. Go templates and Handlebars have no
        `{# #}` comments.
        """
        pattern = (
            _HANDLEBARS_OR_GOLANG_TAG_PATTERN
            if config.profile in {"handlebars", "golang"}
            else _TEMPLATE_TAG_OR_COMMENT_PATTERN
        )
        closed = 0
        opened: list[int] = []
        for token in pattern.finditer(text, start):
            if template_unindent_pattern.match(text, token.start()):
                if opened:
                    opened.pop()
                else:
                    closed += 1
            elif template_indent_pattern.match(text, token.start()):
                opened.append(token.start())
        return closed, opened

    for line_index, line in enumerate(rawcode_flat_list):
        item = line
        markup_start = markup_starts.get(line_index, 0)
        # As for any other tag, one inside a template tag written across lines
        # is part of its text, and spreading it would change that.
        in_template_text = markup_start < 0 or "<" in line[:markup_start]
        was_block_raw = open_block is not None
        block_end = 0
        if open_block:
            contents_start = 0
            if open_block.nesting and ignored_block_tag_lines.get(line_index) is open_block:
                # A tag that ends on this line opened a block of the same kind.
                contents_start = markup_start
                open_block_depth += 1
            block_end, open_block_depth, in_open_block_comment = open_block.end(
                line, contents_start, open_block_depth, in_comment=in_open_block_comment
            )
        opening = ignored_block_opening(config, line, block_end) if block_end >= 0 else None
        # What the line holds outside the blocks it ends and opens.
        markup = line[block_end : opening.start if opening else None] if block_end >= 0 else ""
        # What a line has before the ignored block it opens, as the tag in
        # `{% if x %}<!-- a`, is laid out like any other line.
        ignored_block = ""
        is_safe_closing_tag_ = block_end >= 0 and is_safe_closing_tag(
            config, line[: opening.start] if opening else line
        )
        is_block_raw = was_block_raw and not is_safe_closing_tag_
        if opening and not is_block_raw and line[: opening.start].strip():
            item = line[: opening.start]
            ignored_block = line[opening.start :]
        dedent_after = 0
        indent_level_before = indent_level
        opened_html = 0
        unclosed_closes = 0
        html_dedent = 0
        indented_closes = 0
        closes_nothing_indented = False
        closed_a_template_block = False
        block_takes_level = False

        # Where the text ends of a block that a tag written across lines opens, if it
        # ends on the same line.
        text_end = 0

        is_raw_first_line = opening is not None and not ignored_block and not is_block_raw
        if is_raw_first_line:
            is_block_raw = True

        if not is_block_raw and line_index in ignored_block_tag_lines:
            item = item.lstrip()
            if kind := ignored_block_tag_lines[line_index]:
                end, depth, in_comment = kind.end(line, markup_start)
                if end >= 0:
                    text_end = end
                else:
                    # What comes after the tag is in the block, and stays as written.
                    opening = IgnoredBlockOpening(markup_start, kind, depth, in_comment)
                    ignored_block = line[markup_start:]
                    item = line[:markup_start].lstrip()
                    in_template_text = True
                    # Its contents and its end tag are text, so it is no template block.
                    if in_multiline_tag:
                        multiline_tag_is_block = False
                    elif template_block_stack and line_index in ignored_template_block_lines:
                        block = template_block_stack.pop()
                        dedent_after += block.inner_level - block.level

        # A branch tag that starts the line belongs to this one, even if the line
        # closes it, as `{% else %}b{% endif %}` does.
        innermost_block = template_block_stack[-1] if template_block_stack else None
        closed_blocks = 0
        opened_blocks: list[int] = []
        if not (is_block_raw or was_block_raw) and "{" in item:
            # What goes on with a tag written across lines is no tag of its own.
            blocks_start = 0
            if in_multiline_tag:
                tag_close = _MULTILINE_TAG_CLOSE_PATTERN.search(item)
                blocks_start = tag_close.end() if tag_close else len(item)
            closed_blocks, opened_blocks = template_blocks(item, blocks_start)
            if closed_blocks and in_multiline_tag and multiline_tag_is_block:
                # The first closes the block of that tag, as in `b %}{% endif %}`.
                multiline_tag_is_block = False
                closed_blocks -= 1
            closed_blocks = min(closed_blocks, len(template_block_stack))
            if not template_unindent_pattern.match(item.lstrip()):
                for _ in range(closed_blocks):
                    block = template_block_stack.pop()
                    dedent_after += block.inner_level - block.level
                closed_blocks = 0

        if not (is_block_raw or was_block_raw) and "<" in item:
            opened_html, unclosed_closes = scan_html_tags(item)

            if unclosed_closes:
                popped = min(unclosed_closes, len(open_html_indents))
                indented_closes = 0
                for _ in range(popped):
                    indented_closes += open_html_indents.pop()
                closes_nothing_indented = bool(popped) and not indented_closes
                html_dedent = max(unclosed_closes - opened_html, 0)

        set_leading_closes = set_depth_change = 0
        starts_in_set_string = False
        if in_set_tag:
            starts_in_set_string = bool(set_quote)
            set_leading_closes, set_depth_change, _, set_quote = _line_brackets(item, set_quote)
        # A line of the multiline tag's value sits a level inside the line that opened
        # its innermost open bracket, or inside the tag when none is open. A line that
        # starts by closing that bracket lines up with the line that opened it.
        multiline_close_indent = None
        multiline_opened = 0
        if in_multiline_tag:
            leading, depth_change, lowest, multiline_quote = _line_brackets(item, multiline_quote)
            if leading and multiline_brackets:
                indent_level = multiline_brackets[-1]
                multiline_close_indent = indent * indent_level
            else:
                indent_level = (
                    multiline_brackets[-1] if multiline_brackets else multiline_tag_level
                ) + 1
            del multiline_brackets[max(len(multiline_brackets) + lowest, 0) :]
            multiline_opened = depth_change - lowest

        # A comment or an element after the end of a tag written across lines, as in
        # `) }}{# a #}`, doesn't make the line one of its own: it still ends that tag.
        goes_on_with_a_tag = in_set_tag or in_multiline_tag

        if was_block_raw and not is_block_raw:
            tmp = (indent * indent_level) + item.lstrip() + "\n"

        elif (
            is_raw_first_line
            or (
                not is_block_raw
                and not goes_on_with_a_tag
                and ignored_inline_start_pattern.search(item)
            )
            or (
                not is_block_raw
                and not goes_on_with_a_tag
                and single_line_tag_pattern.search(_without_template_quotes(item.lstrip()))
                and not starts_unclosed_html_tag(item)
                and not template_unindent_pattern.match(item.lstrip())
                and not tag_unindent_line_pattern.match(item.lstrip())
                and not (
                    template_indent_pattern.match(item.lstrip())
                    and (
                        not template_unindent_pattern.search(item)
                        # The block that opens the line goes on after it.
                        or len(item) - len(item.lstrip()) in opened_blocks
                    )
                )
            )
        ):
            tmp = (indent * indent_level) + formatted_item(item) + "\n"

        elif (
            not config.no_set_formatting
            and not is_block_raw
            and in_set_tag
            and _SET_CLOSE_PATTERN.search(item)
        ):
            in_set_tag = False
            # A line that starts with a closing bracket lines up with what that bracket
            # closes, the bare tag close with the tag; anything else is one more line of
            # the value. A line that goes on with a string gets no indentation, which
            # would become part of the string.
            if starts_in_set_string:
                line_level = 0
            elif set_leading_closes:
                line_level = max(indent_level - 1, set_tag_level)
            elif _TAG_CLOSE_START_PATTERN.match(item):
                line_level = set_tag_level
            else:
                line_level = indent_level
            tmp = (indent * line_level) + formatted_item(item) + "\n"
            indent_level = set_tag_level
            set_quote = ""

        elif (
            not config.no_set_formatting
            and not is_block_raw
            and in_set_tag
            and (set_leading_closes or set_depth_change or starts_in_set_string)
        ):
            # A line that starts with a closing bracket lines up with what that bracket
            # closes; the next line follows every bracket this one opens or closes, and
            # stays a level inside the tag, as the rest of the value.
            line_level = max(indent_level - (1 if set_leading_closes else 0), set_tag_level)
            if starts_in_set_string:
                line_level = 0
            tmp = (indent * line_level) + formatted_item(item) + "\n"
            indent_level = max(indent_level + set_depth_change, set_tag_level + 1)

        elif not is_block_raw and in_multiline_tag and _MULTILINE_TAG_CLOSE_PATTERN.search(item):
            if multiline_close_indent is None:
                tmp_level = (
                    multiline_tag_level
                    if _LEADING_CLOSE_BRACKET_PATTERN.match(item)
                    else multiline_tag_level + 1
                )
                multiline_close_indent = indent * tmp_level
            tmp = multiline_close_indent + formatted_item(item) + "\n"
            # Brackets of a tag the line opens are counted from that tag's opener.
            multiline_opened = 0
            indent_level = multiline_tag_level
            if multiline_tag_is_block:
                indent_level = open_template_block(
                    multiline_tag_level, opens_line=multiline_tag_opens_line
                )
            if unclosed_closes and tag_unindent_pattern.search(item.lstrip()):
                indent_level = max(indent_level - 1, 0)
            if multiline_open := _MULTILINE_TAG_OPEN_PATTERN.search(item):
                multiline_tag_level = indent_level
                _, opened, lowest, multiline_quote = _line_brackets(
                    item[multiline_open.start() + 2 :], ""
                )
                multiline_brackets = [multiline_tag_level] * (opened - lowest)
                multiline_tag_is_block = multiline_open.start() in opened_blocks
                multiline_tag_opens_line = False
                if multiline_tag_is_block:
                    opened_blocks.pop()
                indent_level += 1
            else:
                in_multiline_tag = False

        elif not is_block_raw and in_multiline_tag:
            tmp = (indent * indent_level) + formatted_item(item) + "\n"

        elif (
            not is_block_raw
            and not is_safe_closing_tag_
            and tag_unindent_pattern.search(item.lstrip())
            and (
                unclosed_closes > opened_html
                or item.lstrip().startswith("</")
                or template_unindent_pattern.match(item.lstrip())
                or _TEMPLATE_NAMED_CLOSING_TAG_PATTERN.search(item)
            )
            and not starts_unclosed_html_tag(item)
            and not tag_unindent_line_pattern.match(item.lstrip())
        ):
            if inline_slt_no_attrs_pattern.search(item) or inline_slt_attrs_pattern.search(item):
                tmp = (indent * indent_level) + formatted_item(item) + "\n"
                indent_level = max(indent_level - 1, 0)
            elif template_block_stack and template_unindent_pattern.match(item.lstrip()):
                block = template_block_stack[-1]
                saved_level = block.level
                own_levels = block.inner_level - block.level
                closed_a_template_block = True
                indent_level = close_template_block(indent_level)
                tmp = (indent * min(indent_level, saved_level)) + formatted_item(item) + "\n"
                # The outer blocks the line closes too, as in `{% endif %}{% endfor %}`.
                for _ in range(closed_blocks - 1):
                    own_levels += template_block_stack[-1].inner_level
                    own_levels -= template_block_stack[-1].level
                    indent_level = close_template_block(indent_level)
                # Closing a block also gives back the levels of the tags left
                # open in it, so closing those tags here gives back no more.
                given_back = indent_level_before - indent_level - own_levels
                indented_closes = max(indented_closes - max(given_back, 0), 0)
                if not unclosed_closes:
                    for _ in opened_blocks:
                        indent_level = open_template_block(indent_level)
                    opened_blocks = []
            elif closes_nothing_indented or (
                not template_block_stack
                and not unclosed_closes
                and template_unindent_pattern.match(item.lstrip())
            ):
                # An end tag with no block open to close, as a stray
                # `{% endif %}`, stays at the level of what it is written in.
                tmp = (indent * indent_level) + formatted_item(item) + "\n"

            else:
                floor = template_block_stack[-1].inner_level if template_block_stack else 0
                floor_held = indent_level - 1 < floor
                if floor_held:
                    html_dedent = 0
                indent_level = max(indent_level - 1, floor)
                tmp = (indent * indent_level) + formatted_item(item) + "\n"

        elif not is_block_raw and tag_unindent_line_pattern.match(item.lstrip()):
            if innermost_block:
                delta = indent_level - innermost_block.inner_level
                if innermost_block.branch_delta is None:
                    innermost_block.branch_delta = delta
                elif innermost_block.branch_delta != delta:
                    innermost_block.consistent = False
                tmp = (indent * innermost_block.level) + formatted_item(item) + "\n"
                indent_level = innermost_block.inner_level
            else:
                tmp = (indent * indent_level) + formatted_item(item) + "\n"

        elif (
            not config.no_set_formatting
            and not is_block_raw
            and not in_set_tag
            and (set_open := _SET_OPEN_PATTERN.search(item))
        ):
            tmp = (indent * indent_level) + formatted_item(item) + "\n"
            set_tag_level = indent_level
            # The value starts a level in, or one per bracket it leaves open, as in
            # `outer(inner(`.
            _, opened, _, set_quote = _line_brackets(item[set_open.end(1) :], "")
            indent_level += max(opened, 1)
            in_set_tag = True

        elif (
            not is_block_raw
            and not config.preserve_leading_space
            and not in_set_tag
            and not in_multiline_tag
            and (multiline_open := _MULTILINE_TAG_OPEN_PATTERN.search(item))
            and not starts_unclosed_html_tag(item)
        ):
            tmp = (indent * indent_level) + formatted_item(item) + "\n"
            in_multiline_tag = True
            multiline_tag_level = indent_level
            # The opener's own braces are not part of the value.
            _, opened, lowest, multiline_quote = _line_brackets(
                item[multiline_open.start() + 2 :], ""
            )
            multiline_brackets = [multiline_tag_level] * (opened - lowest)
            multiline_tag_is_block = multiline_open.start() in opened_blocks
            multiline_tag_opens_line = not item[: multiline_open.start()].strip()
            if multiline_tag_is_block:
                opened_blocks.pop()
            indent_level += 1

        elif not is_block_raw and (
            tag_indent_pattern.match(item.lstrip())
            or prefixed_template_tag_indent_pattern.match(item.lstrip())
        ):
            tmp = (indent * indent_level) + formatted_item(item) + "\n"
            if not item.lstrip().startswith("<"):
                if opened_blocks and not item[: opened_blocks[0]].strip(" (["):
                    indent_level = open_template_block(indent_level)
                    del opened_blocks[0]
                    block_takes_level = True
            elif opened_html or not opened_blocks:
                indent_level += 1

        elif is_safe_closing_tag_ and not is_block_raw:
            tmp = (indent * indent_level) + formatted_item(item) + "\n"

        elif is_block_raw or not item.strip():
            if (
                config.profile in {"jinja", "askama", "tera", "liquid", "nunjucks"}
                and is_block_raw
                and _TEXTAREA_CLOSE_PATTERN.search(item)
                and output_ends_with(("-}}", "-%}"))
            ):
                tmp = (indent * indent_level) + item.lstrip() + "\n"
            else:
                tmp = item + "\n"

        elif config.preserve_leading_space and _SINGLE_LINE_TEMPLATE_TAG_PATTERN.search(item):
            tmp = (indent * indent_level) + item.lstrip() + "\n"

        elif not config.preserve_leading_space:
            tmp = (indent * indent_level) + item + "\n"
        else:
            tmp = item + "\n"

        if multiline_opened:
            multiline_brackets.extend([indent_level] * multiline_opened)

        opened_tag_takes_level = indent_level > indent_level_before and not block_takes_level
        if unclosed_closes:
            # Each close gives back the level its tag took, as in
            # `</span></a>`, and a tag the line leaves open, as in
            # `</b><i>`, takes one of them over. None comes from before the
            # template block the line is in once a block it also closes, as
            # in `</span></div>{% endif %}`, has given back its own.
            owed = indented_closes
            if not closed_a_template_block:
                owed += indent_level - indent_level_before
            if opened_html and owed > 0:
                opened_tag_takes_level = True
                owed -= 1
            floor = template_block_stack[-1].inner_level if template_block_stack else 0
            room = indent_level - dedent_after - floor
            dedent_after += max(min(owed, room), 0)
        elif html_dedent:
            stripped_item = item.lstrip()
            already_given_back = indent_level < indent_level_before
            took_no_level_of_its_own = indent_level == indent_level_before or not (
                stripped_item.startswith("<") and not stripped_item.startswith("</")
            )
            if already_given_back and not closed_a_template_block:
                html_dedent = 0
            elif took_no_level_of_its_own:
                html_dedent = min(html_dedent, indented_closes)
            dedent_after += html_dedent

        left_open = opened_html
        opened_tag_takes_level = opened_tag_takes_level and bool(left_open)
        if opened_html:
            if opened_tag_takes_level:
                open_html_indents.append(True)
                opened_html -= 1
            elif indent_level < indent_level_before:
                indent_level += 1
                opened_tag_takes_level = True
                open_html_indents.append(True)
                opened_html -= 1
            open_html_indents.extend([False] * opened_html)

        if dedent_after:
            indent_level = max(indent_level - dedent_after, 0)

        for start in opened_blocks:
            level = multiline_tag_level if in_multiline_tag else indent_level
            if opened_tag_takes_level and scan_html_tags(item[start:])[0] == left_open:
                level -= 1
            open_template_block(level, opens_line=False)

        if ignored_block:
            before = tmp.removesuffix("\n")
            tmp = before + ignored_block + "\n"
            if not in_template_text:
                tmp = format_ignored_block_opening(tmp, len(before))
        elif is_raw_first_line:
            if not in_template_text:
                tmp = format_ignored_block_opening(tmp, len(tmp) - len(tmp.lstrip()))
        elif not is_block_raw and not in_template_text:
            # What a line holds before the end of the block is still its text.
            layout_start = 0
            if was_block_raw:
                layout_start = len(tmp) - len(markup) - 1
            elif text_end:
                layout_start = len(tmp) - (len(line) - text_end) - 1
            tmp = format_html_attributes(tmp[layout_start:], tmp[:layout_start])

        if was_block_raw and block_end >= 0:
            opened, closed = scan_html_tags(markup)
            if closed:
                kept = max(len(open_html_indents) - closed, 0)
                indent_level = max(indent_level - sum(open_html_indents[kept:]), 0)
                del open_html_indents[kept:]
            open_html_indents.extend([False] * opened)
            closed_blocks, opened_blocks = template_blocks(markup)
            for _ in range(min(closed_blocks, len(template_block_stack))):
                indent_level = close_template_block(indent_level)
            # The end of the block stays where it is, so what comes right after
            # it, as in `-->{% if x %}`, is the start of the line that is laid out.
            for start in opened_blocks:
                indent_level = open_template_block(
                    indent_level, opens_line=not markup[:start].strip()
                )

        if opening:
            open_block, open_block_depth = opening.kind, opening.depth
            in_open_block_comment = opening.in_comment
        elif block_end >= 0:
            open_block = None

        beautified_lines.append(tmp)

    # The strings are whole again before sets and calls are laid out, which
    # read their values as data.
    beautified_code = restore_template_string_newlines("".join(beautified_lines))

    def format_data(
        config: Config,
        contents: str,
        tag_size: int,
        leading_space: str,
        *,
        quote_style: QuoteStyle = QuoteStyle.ALWAYS_DOUBLE,
        normalize_string_quotes: bool = False,
    ) -> str:
        """Lay out the contents of a set assignment or function call.

        json.dumps produces relative indentation, which has to be shifted
        by leading_space. The fallback keeps the absolute indentation the
        indent pass already applied, so its lines are joined unshifted.
        Contents spread over several lines that are neither data nor a
        literal have no layout to give them, so they are left as written, and
        so are contents with the character that holds a backslash.
        """
        if _HELD_BACKSLASH in contents:
            return contents.strip(" \t")

        joiner = "\n"
        source = _hold_backslashes(contents)
        try:
            data = _load_json(config, source)
            layout = json.dumps(
                data,
                trailing_commas=False,
                ensure_ascii=False,
                quote_keys=True,
                quote_style=quote_style,
            )

            is_expanded = tag_size + len(layout) >= config.max_line_length
            if is_expanded:
                layout = json.dumps(
                    data,
                    indent=config.indent_size,
                    trailing_commas=False,
                    ensure_ascii=False,
                    quote_keys=True,
                    quote_style=quote_style,
                )

            contents = _restore_backslashes(layout)
            if is_expanded:
                joiner = f"\n{leading_space}"

        except Exception:
            try:
                literal = ast.literal_eval(source)
                # A string json cannot read, as `"a" "b"`, is left as written
                # too: str() would drop its quotes and leave a name.
                evaluated = (
                    None if isinstance(literal, str) else _with_strings_of(contents, str(literal))
                )
            except Exception:
                literal = evaluated = None
            if evaluated is None:
                if "\n" in contents:
                    return contents.strip(" \t")
                contents = contents.strip()
            elif isinstance(literal, (dict, list)) and evaluated != contents.strip():
                # Without the parentheses around a value in it, as in `[("a")]`, json
                # may read it.
                return format_data(
                    config,
                    evaluated,
                    tag_size,
                    leading_space,
                    quote_style=quote_style,
                    normalize_string_quotes=normalize_string_quotes,
                )
            else:
                added_parentheses = evaluated.startswith("(") and not _has_outer_parentheses(
                    contents
                )
                contents = evaluated[1:-1] if added_parentheses else evaluated

            if normalize_string_quotes:
                contents = _format_string_tokens(contents, quote_style)

        # split on "\n" alone: str.splitlines() also breaks on U+2028, U+0085
        # and form feed, which are content, as in a string argument
        return joiner.join(contents.removesuffix("\n").split("\n"))

    spread = False

    @cache
    def open_tag_start(html: str, line_start: int) -> int:
        """Where the tag starts that goes on after its line, or -1."""
        line_end = html.find("\n", line_start)
        for tag in _TAG_ON_LINE_PATTERN.finditer(html, line_start, line_end):
            if tag["left_open"] is not None:
                return tag.start()
        return -1

    def note_spread(html: str, match: re.Match[str], laid_out: str) -> str:
        """Note a change that what is around the match was not laid out for.

        That is a line break the match got or lost, or another width in front
        of a tag whose attributes are aligned on the lines after it.
        """
        nonlocal spread
        written = match.group()
        if spread or laid_out == written:
            return laid_out
        line_start = html.rfind("\n", 0, match.start()) + 1
        if ("\n" in laid_out) != ("\n" in written):
            line_end = html.find("\n", match.end())
            spread = bool(
                html[line_start : match.start()].strip() or html[match.end() : line_end].strip()
            )
        elif len(laid_out.rpartition("\n")[2]) != len(written.rpartition("\n")[2]):
            last_line_start = html.rfind("\n", 0, match.end()) + 1
            spread = open_tag_start(html, last_line_start) >= match.end()
        return laid_out

    def format_set(config: Config, html: str, match: re.Match[str]) -> str:
        if inside_ignored_block(config, html, match):
            return match.group()

        indent = match.group(1)
        leading_space = _line_indent(html, match.start(2))
        open_bracket = match.group(2)
        tag = match.group(3)
        close_bracket = match.group(5)
        contents = match.group(4).strip()
        contents_split = contents.split("=", 1)

        if len(contents_split) > 1:
            contents = (
                contents_split[0].strip()
                + " = "
                + format_data(
                    config,
                    contents_split[-1],
                    len(f"{open_bracket} {tag}  {close_bracket}"),
                    leading_space,
                    quote_style=_string_quotes(config, html, match.start(2), contents_split[-1]),
                )
            )

        return note_spread(html, match, f"{indent}{open_bracket} {tag} {contents} {close_bracket}")

    def format_function(config: Config, html: str, match: re.Match[str]) -> str:
        if inside_ignored_block(config, html, match):
            return match.group()

        indent = match["indent"]
        leading_space = _line_indent(html, match.start("open"))
        open_bracket = match["open"]
        name = match["name"]
        tag = name.strip()
        # A call written on a line of its own after the "{{" stays there, as
        # the closing "}}" does: its lines were indented for that layout, and
        # lifting the call onto the "{{" line left them a level too deep
        # until the next run. They are laid out from the call's own line.
        opening_gap = " "
        name_gap = name[: len(name) - len(name.lstrip())]
        if "\n" in name_gap:
            opening_gap = name_gap[name_gap.find("\n") :]
            leading_space = opening_gap[opening_gap.rfind("\n") + 1 :]
        index = match["index"] or ""
        close_bracket = match["close"]
        quote_style = _string_quotes(config, html, match.start("open"), match["paren"])

        contents = format_data(
            config,
            match["paren"][1:-1],
            len(f"{open_bracket} {tag}() {close_bracket}"),
            leading_space,
            quote_style=quote_style,
            normalize_string_quotes=config.profile == "jinja"
            and quote_style in {QuoteStyle.ALWAYS_SINGLE, QuoteStyle.ALWAYS_DOUBLE},
        )

        separator = " " if close_bracket.lstrip("-+").startswith("}}") else match["gap"]
        closing_space = leading_space if contents.endswith("\n") else ""
        return note_spread(
            html,
            match,
            f"{indent}{open_bracket}{opening_gap}{tag}({contents}{closing_space})"
            f"{index}{separator}{close_bracket}",
        )

    if not config.no_set_formatting:
        beautified_code = _SET_CONTENT_PATTERN.sub(
            partial(format_set, config, beautified_code), beautified_code
        )

    if not config.no_function_formatting:
        beautified_code = _FUNCTION_CONTENT_PATTERN.sub(
            partial(format_function, config, beautified_code), beautified_code
        )

    if not config.preserve_blank_lines:
        beautified_code = beautified_code.lstrip(COLLAPSIBLE_WHITESPACE)

    return beautified_code.rstrip(COLLAPSIBLE_WHITESPACE) + "\n", spread
