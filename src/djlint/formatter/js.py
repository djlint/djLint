"""djLint function to call jsbeautifier."""

from __future__ import annotations

from typing import TYPE_CHECKING

from djlint.formatter.beautifier import format_blocks, raw_text_block_pattern
from djlint.formatter.tokenizer import tokenize_attributes, tokenize_tags

if TYPE_CHECKING:
    from typing import Final

    from djlint.settings import Config


_SCRIPT_BLOCK_PATTERN: Final = raw_text_block_pattern("script")

# The types a browser runs as javascript, those it reads as json, and the
# jsx that babel runs in the browser. Any other type makes the element a data
# block, such as a client side template written in html, which the beautifier
# would take apart as javascript.
_CODE_TYPES: Final = frozenset((
    "",
    "module",
    "importmap",
    "speculationrules",
    "application/json",
    "application/ecmascript",
    "application/javascript",
    "application/x-ecmascript",
    "application/x-javascript",
    "text/babel",
    "text/ecmascript",
    "text/javascript",
    "text/javascript1.0",
    "text/javascript1.1",
    "text/javascript1.2",
    "text/javascript1.3",
    "text/javascript1.4",
    "text/javascript1.5",
    "text/jscript",
    "text/json",
    "text/jsx",
    "text/livescript",
    "text/x-ecmascript",
    "text/x-javascript",
))


def has_unicode_line_break(source: str) -> bool:
    """Whether the source has a U+2028 or U+2029.

    The beautifier cannot lay out such a source: it adds a space after one in a
    string, and ends every line with one that comes before the first newline.
    """
    return "\u2028" in source or "\u2029" in source


def _holds_code(opening_tag: str, source: str) -> bool:
    """Whether the script and its type are ones the beautifier can read.

    Every type attribute in the opening tag is checked, so a conditional such
    as `{% if a %}type="text/javascript"{% else %}type="text/html"{% endif %}`
    leaves the script alone. A type a template tag writes may be anything, so
    the script is left alone too.
    """
    if has_unicode_line_break(source):
        return False

    token = next(tokenize_tags(opening_tag), None)
    if token is None:
        return False
    for attribute in tokenize_attributes(opening_tag, token.name_end, token.attributes_end):
        if attribute.name.lower() == "type":
            script_type = (
                ""
                if attribute.value_start is None or attribute.value_end is None
                else opening_tag[attribute.value_start : attribute.value_end].strip().lower()
            )
            if "{" in script_type or (
                script_type not in _CODE_TYPES and not script_type.endswith("+json")
            ):
                return False
    return True


def format_js(html: str, config: Config) -> tuple[str, bool]:
    """Format javascript inside <script> tags, and tell if one amid a line was spread over several."""
    import jsbeautifier  # noqa: PLC0415

    return format_blocks(
        html,
        config,
        pattern=_SCRIPT_BLOCK_PATTERN,
        beautify=jsbeautifier.beautify,
        beautifier_config=config.js_config,
        holds_code=_holds_code,
    )
