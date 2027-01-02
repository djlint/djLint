"""Djlint reformat html files.

Much code is borrowed from https://github.com/rareyman/HTMLBeautify, many thanks!
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from djlint.chameleon import hold_closed_elements, restore_closed_elements
from djlint.formatter.attribute_values import format_attribute_values
from djlint.formatter.class_attributes import (
    encode_template_string_newlines,
    restore_class_attribute_newlines,
    restore_verbatim_attribute_newlines,
)
from djlint.formatter.compress import compress_html
from djlint.formatter.condense import clean_whitespace, condense_html
from djlint.formatter.endblocks import name_endblocks
from djlint.formatter.entities import format_entities
from djlint.formatter.expand import expand_html
from djlint.formatter.indent import indent_html
from djlint.formatter.load_tags import sort_load_tags
from djlint.formatter.mako import mask_chameleon, mask_mako, restore_mako
from djlint.formatter.template_strings import hold_text, restore_text
from djlint.helpers import (
    mask_cdata,
    mask_highlighted_code,
    mask_unformatted_blocks,
    restore_cdata,
    restore_highlighted_code,
    restore_unformatted_blocks,
)
from djlint.patterns import compile_pattern

if TYPE_CHECKING:
    from pathlib import Path
    from typing import Final

    from djlint.formatter.mako import MaskedMako
    from djlint.settings import Config


_CARRIAGE_RETURN_LINE_ENDING_PATTERN: Final = compile_pattern(r"\r\n?")
# The profiles whose templates may hold Mako's line syntax.
_MAKO_PROFILES: Final = frozenset(("mako", "all"))


def formatter(config: Config, rawcode: str) -> str:
    """Format a html string.

    Line endings are normalized with a pattern rather than
    str.splitlines(), which also breaks on U+2028, U+0085 and form feed.
    Those are content: rewriting one as a newline breaks a javascript
    string that holds it.
    """
    formatted, spread = _format_once(config, rawcode)
    return _format_once(config, formatted)[0] if spread else formatted


def _format_once(config: Config, rawcode: str) -> tuple[str, bool]:
    """Format, and tell if what is amid a line got another shape.

    A tag, a script or a style may be spread over several lines, and a tag
    written over several may be joined, or get another width, as an endblock
    does with a name. What is around it is laid out before it, for the shape
    it had until then.
    """
    # A byte order mark is not markup: set it aside rather than let it count
    # as text in front of the first tag.
    markup = rawcode.removeprefix("\ufeff")
    if not markup:
        return rawcode, False
    byte_order_mark = rawcode[: len(rawcode) - len(markup)]

    normalized_code = _CARRIAGE_RETURN_LINE_ENDING_PATTERN.sub("\n", markup).removesuffix("\n")
    mako_masked: list[MaskedMako] = []
    if config.profile in _MAKO_PROFILES:
        normalized_code, mako_masked = mask_mako(
            normalized_code, expressions=config.profile == "mako"
        )
    elif config.profile == "chameleon":
        swapped = mask_chameleon(normalized_code)
        if swapped is None:
            return rawcode, False
        normalized_code, mako_masked = swapped
        normalized_code = hold_closed_elements(normalized_code)
    highlighted_code: list[tuple[str, str]] = []
    if config.profile == "liquid":
        normalized_code, highlighted_code = mask_highlighted_code(normalized_code)
    normalized_code, cdata = mask_cdata(normalized_code)
    normalized_code, unformatted_blocks = mask_unformatted_blocks(normalized_code)
    normalized_code, holds_text = hold_text(normalized_code, config)

    normalized_code = format_entities(normalized_code, config)
    normalized_code = sort_load_tags(normalized_code, config)
    normalized_code = format_attribute_values(normalized_code, config)

    compressed = compress_html(normalized_code, config)

    expanded = expand_html(encode_template_string_newlines(compressed), config)

    condensed = clean_whitespace(expanded, config)

    indented_code, spread = indent_html(condensed, config)

    beautified_code, moved = condense_html(indented_code, config, authored_html=compressed)
    spread = spread or moved

    beautified_code, moved = name_endblocks(beautified_code, config)
    spread = spread or moved

    if config.format_css:
        from djlint.formatter.css import format_css  # noqa: PLC0415

        beautified_code, spread_css = format_css(beautified_code, config)
        spread = spread or spread_css

    if config.format_js:
        from djlint.formatter.js import format_js  # noqa: PLC0415

        beautified_code, spread_js = format_js(beautified_code, config)
        spread = spread or spread_js

    if config.preserve_class_newlines:
        beautified_code = restore_class_attribute_newlines(beautified_code)

    beautified_code = restore_verbatim_attribute_newlines(beautified_code)

    if holds_text:
        beautified_code = restore_text(beautified_code)

    beautified_code = restore_unformatted_blocks(beautified_code, unformatted_blocks)
    beautified_code = restore_cdata(beautified_code, cdata)

    if config.profile == "chameleon":
        beautified_code = restore_closed_elements(beautified_code)
    restored = restore_mako(beautified_code, mako_masked)
    if restored is not None:
        restored = restore_highlighted_code(restored, highlighted_code)
    if restored is None:
        return rawcode, False

    return byte_order_mark + _match_source_line_endings(restored, rawcode), spread


def _match_source_line_endings(formatted: str, rawcode: str) -> str:
    """Write CRLF back when the source's first line ending used one."""
    first_newline = rawcode.find("\n")
    if first_newline < 0 or rawcode[max(first_newline - 1, 0)] != "\r":
        return formatted

    return formatted.replace("\r", "").replace("\n", "\r\n")


def reformat_string(
    config: Config, rawcode: str, filename: str
) -> tuple[dict[str, tuple[str, ...]], str]:
    """Reformat an html string."""
    beautified_code = formatter(config, rawcode)
    # Most templates come out unchanged, and they don't need difflib.
    if beautified_code == rawcode:
        return {filename: ()}, beautified_code

    import difflib  # noqa: PLC0415

    return {
        filename: tuple(difflib.unified_diff(rawcode.splitlines(), beautified_code.splitlines()))
    }, beautified_code


def reformat_file(config: Config, this_file: Path) -> dict[str, tuple[str, ...]]:
    """Reformat html file."""
    with this_file.open(encoding="utf-8", newline="") as f:
        rawcode = f.read()

    format_message, beautified_code = reformat_string(config, rawcode, str(this_file))

    if config.check is not True and beautified_code != rawcode:
        # Encoded first: if that fails, the file is still whole.
        this_file.write_bytes(beautified_code.encode("utf-8"))

    return format_message
