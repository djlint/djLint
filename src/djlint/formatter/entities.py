"""Write entity references as the characters they name."""

from __future__ import annotations

from html import unescape
from html.entities import html5
from typing import TYPE_CHECKING

from djlint.helpers import inside_ignored_block, inside_template_block
from djlint.patterns import compile_pattern

if TYPE_CHECKING:
    from typing import Final

    import regex as re

    from djlint.settings import Config


# A name is read whole, so `&copyMask` is not taken for `&copy`, and one
# without a ";" is text before "=", as a browser reads it in an attribute.
_ATTRIBUTE_REFERENCE_PATTERN: Final = compile_pattern(
    r"&(#[0-9]+|#[xX][0-9A-Fa-f]+|[A-Za-z][A-Za-z0-9]*+(?:;|(?!=)))"
)


def has_attribute_reference(value: str) -> bool:
    """Return whether a browser reads a character reference in an attribute value."""
    return "&" in value and any(
        name.startswith("#") or name in html5
        for name in _ATTRIBUTE_REFERENCE_PATTERN.findall(value)
    )


def format_entities(html: str, config: Config) -> str:
    """Replace an entity reference with the character it names.

    The entities left alone are the ones that have to survive: `&lt;`,
    `&amp;` and the rest carry syntax, and an invisible one such as
    `&zwnj;` or `&#10;` cannot be reviewed as a literal. That is the same
    set `H023` allows, and the pattern is shared with it. An entity naming
    nothing, such as the misspelled `&mdsah;`, is left as written for the
    rule to go on reporting.

    One written inside a template tag is not html text but part of the
    tag, so `{% trans "a &mdash; b" %}` keeps the translation key it was
    written with, as the rule already leaves it alone.
    """
    if config.no_entity_formatting or config.entity_pattern is None:
        return html

    def replace(match: re.Match[str]) -> str:
        if inside_ignored_block(config, html, match) or inside_template_block(config, html, match):
            return match.group()
        character = unescape(match.group())
        # `unescape` drops a control character such as `&#1;`, and reads
        # only the start of `&ltb;` or `&copyright;`, leaving the rest and
        # its semicolon.
        if not character or (len(character) > 1 and character.endswith(";")):
            return match.group()
        return character

    return config.entity_pattern.sub(replace, html)
