"""Shared driver for the css and js beautifiers."""

from __future__ import annotations

from typing import TYPE_CHECKING

import regex as re

from djlint.const import TAG_ATTRIBUTES
from djlint.formatter.mako import holds_mako
from djlint.helpers import (
    RE_FLAGS_IS,
    child_of_unformatted_block,
    inside_verbatim_trans_block,
    mask_raw_text_bodies,
    mask_template_tags,
    restore_template_tags,
)
from djlint.patterns import compile_pattern

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from typing import Any, Final

    from djlint.settings import Config


def raw_text_block_pattern(tag: str) -> re.Pattern[str]:
    """Match an opening tag and its contents.

    A template tag in the opening tag is read whole, so a ">" in one, as in
    data-x="{{ "a > b" }}", is not taken for the start of the contents. A
    tag that no closing tag follows has none for any tag after it either,
    so the search ends there rather than reading the rest of the file again
    from each.
    """
    return compile_pattern(
        rf"(<{tag}\b{TAG_ATTRIBUTES}>)(?:(.*?)(?=</{tag}>)|.*+(*SKIP)(*FAIL))", RE_FLAGS_IS
    )


# How many more runs a beautifier gets to settle on a layout of its own.
MAX_SETTLING_RUNS: Final = 3

# Comments, quoted strings and CDATA delimiters in CSS or JavaScript.
_CSS_CDATA_PATTERN: Final = compile_pattern(
    r"""
      (?P<comment>/\*.*?(?:\*/|\Z))
    | "(?:[^"\\\n]++|\\[\s\S])*+(?:"|(?=\n)|\Z)
    | '(?:[^'\\\n]++|\\[\s\S])*+(?:'|(?=\n)|\Z)
    | (?P<open><!\[CDATA\[)
    | (?P<close>\]\]>)
    """,
    re.S | re.X,
)
_JS_CDATA_PATTERN: Final = compile_pattern(
    r"""
      (?P<comment>
          /\*.*?(?:\*/|\Z)
        | //[^\n]*+
        | \A\s*+<!--[^\n]*+
      )
    | "(?:[^"\\\n]++|\\[\s\S])*+(?:"|(?=\n)|\Z)
    | '(?:[^'\\\n]++|\\[\s\S])*+(?:'|(?=\n)|\Z)
    | (?P<bt>`)
    | (?P<lbrace>\{)
    | (?P<rbrace>\})
    | (?P<open><!\[CDATA\[)
    | (?P<close>\]\]>)
    """,
    re.S | re.X,
)
_JS_TEMPLATE_PATTERN: Final = compile_pattern(
    r"(?:[^`\\$]++|\\[\s\S]|\$(?!\{))*+(?P<end>`|\$\{|\Z)", re.S
)


def _has_bare_cdata(source: str, *, js: bool) -> bool:
    """Whether the source holds a CDATA delimiter outside comments and strings.

    A beautifier reads a bare `<![CDATA[` or `]]>` as operators, breaking the
    section and changing it again on the next run. One written in a comment, as
    in `//<![CDATA[` or `/*<![CDATA[*/`, or in a string literal stays intact.
    """
    if "<![CDATA[" not in source:
        return False

    pattern = _JS_CDATA_PATTERN if js else _CSS_CDATA_PATTERN
    in_commented_cdata = False
    in_template = False
    template_braces: list[int] = []
    pos = 0
    end = len(source)

    while pos < end:
        if in_template:
            tpl_match = _JS_TEMPLATE_PATTERN.match(source, pos)
            if tpl_match is None:
                break
            pos = tpl_match.end()
            marker = tpl_match.group("end")
            if marker == "`":
                in_template = False
            elif marker == "${":
                in_template = False
                template_braces.append(0)
            else:
                break
            continue

        token = pattern.search(source, pos)
        if token is None:
            break
        pos = token.end()

        if (comment := token.group("comment")) is not None:
            open_pos = comment.rfind("<![CDATA[")
            close_pos = comment.rfind("]]>")
            if open_pos > close_pos:
                in_commented_cdata = True
            elif close_pos >= 0:
                in_commented_cdata = False
        elif js and token.group("bt") is not None:
            in_template = True
        elif js and token.group("lbrace") is not None:
            if template_braces:
                template_braces[-1] += 1
        elif js and token.group("rbrace") is not None:
            if template_braces:
                if template_braces[-1] == 0:
                    template_braces.pop()
                    in_template = True
                else:
                    template_braces[-1] -= 1
        elif token.group("open") is not None or (
            token.group("close") is not None and in_commented_cdata
        ):
            return True
    return False


def beautify_indented(
    source: str,
    beautify: Callable[[str, dict[str, Any]], str],
    beautifier_config: Mapping[str, Any],
    indent: str,
    *,
    level: int,
) -> str | None:
    """Beautify source at an indent level, with every line it moves below `indent`.

    The beautifier options cannot express a fixed leading indent, so the
    source is laid out twice at different indent levels; the lines that move
    are the ones the beautifier owns, and only those take `indent`. The
    second run may be wider by that level, so both wrap at the same places.
    If they still differ in lines, every line is taken as the beautifier's,
    or None is returned where one may be part of a string.

    The beautifier does not always reach its own layout in one run: a
    ternary written over lines comes out one way, and that way again comes
    out another. It is run until it leaves its output alone, so formatting
    the file a second time changes nothing.
    """
    options = dict(beautifier_config)
    options["indent_level"] = level
    laid_out = beautify(source, options)
    for _ in range(MAX_SETTLING_RUNS):
        again = beautify(laid_out, options)
        if again == laid_out:
            break
        laid_out = again
    if not indent:
        return laid_out

    lines = laid_out.split("\n")
    options["indent_level"] = level + 1
    if options.get("wrap_line_length"):
        options["wrap_line_length"] += (
            1 if options.get("indent_with_tabs") else options.get("indent_size", 4)
        )
    shifted = beautify(laid_out, options).split("\n")
    comparable = len(lines) == len(shifted)
    if not comparable and ("`" in laid_out or "\\\n" in laid_out):
        return None

    return "\n".join(
        line if not line or (comparable and line == shifted[index]) else f"{indent}{line}"
        for index, line in enumerate(lines)
    )


def format_blocks(
    html: str,
    config: Config,
    *,
    pattern: re.Pattern[str],
    beautify: Callable[[str, dict[str, Any]], str],
    beautifier_config: Mapping[str, Any],
    holds_code: Callable[[str, str], bool] = lambda _opening_tag, _source: True,
    js: bool = False,
) -> tuple[str, bool]:
    """Beautify the contents of every block, and tell if one amid a line was spread over several.

    `holds_code` says from the opening tag and the contents whether the
    beautifier can read them.

    The blocks are looked for with the bodies of the raw text elements and
    the comments blanked, so a `<style` written in a javascript string, as
    in `new RegExp("<style(.*?)>")`, or a `<script>` in a comment starts no
    block.
    """
    spread = False

    def format_block(match: re.Match[str]) -> str:
        nonlocal spread
        opening_tag, source = (html[slice(*match.span(group))] for group in (1, 2))

        if (
            not source.strip()
            or holds_mako(config.profile, source)
            or not holds_code(opening_tag, source)
            or child_of_unformatted_block(config, html, match)
            or inside_verbatim_trans_block(config, html, match)
        ):
            return html[match.start() : match.end()]

        masked, replacements = mask_template_tags(config, source)
        if _has_bare_cdata(masked, js=js):
            return html[match.start() : match.end()]

        # The contents go below the line the tag is on, also when the tag
        # follows other markup there, as in `<span>a</span><script>`.
        line_start = html.rfind("\n", 0, match.start()) + 1
        before_tag = html[line_start : match.start()]
        indent = " " * (len(before_tag) - len(before_tag.lstrip(" ")))
        beautified = beautify_indented(masked, beautify, beautifier_config, indent, level=1)
        # In `1{{ zeros }}` the marker is taken apart as the end of a number.
        if beautified is None or any(marker not in beautified for marker, _ in replacements):
            return html[match.start() : match.end()]
        if not spread and "\n" not in source:
            closing_tag_end = html.index(">", match.end()) + 1
            line_end = html.find("\n", closing_tag_end)
            spread = bool(before_tag.strip() or html[closing_tag_end:line_end].strip())
        beautified = f"\n{beautified}"

        for marker, _ in replacements:
            if marker.startswith("/*"):
                beautified = re.sub(
                    rf"\n[ \t]*\n([ \t]*{re.escape(marker)}[ \t]*(?=\n|$))", r"\n\1", beautified
                )

        return f"{opening_tag}{restore_template_tags(beautified, replacements).rstrip()}\n{indent}"

    output: list[str] = []
    previous_end = 0
    for match in pattern.finditer(mask_raw_text_bodies(html, comments=True)):
        output.extend((html[previous_end : match.start()], format_block(match)))
        previous_end = match.end()
    output.append(html[previous_end:])
    return "".join(output), spread
