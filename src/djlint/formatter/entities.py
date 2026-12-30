"""Write entity references as the characters they name."""

from __future__ import annotations

from html import unescape
from html.entities import html5
from typing import TYPE_CHECKING

from djlint.const import COLLAPSIBLE_WHITESPACE
from djlint.helpers import inside_ignored_block, inside_template_block
from djlint.patterns import compile_pattern

if TYPE_CHECKING:
    from typing import Final

    import regex as re

    from djlint.settings import Config


# A name is read whole, so `&copyMask` is not taken for `&copy`, and one
# without a ";" is text before "=", as a browser reads it in an attribute.
_ATTRIBUTE_REFERENCE_PATTERN: Final = compile_pattern(
    r"&(?:#(?:[0-9]+|[xX][0-9A-Fa-f]+);?|([A-Za-z][A-Za-z0-9]*+(?:;|(?!=))))"
)


def read_attribute_references(value: str) -> tuple[str, list[str]] | None:
    """Read an attribute value as a browser does, and say how each character was written.

    None if a reference stands for whitespace, which could not be told from
    layout, or for a character Python drops.
    """
    text: list[str] = []
    sources: list[str] = []
    position = 0
    for reference in _ATTRIBUTE_REFERENCE_PATTERN.finditer(value):
        name = reference.group(1)
        if name and name not in html5:
            continue
        try:
            characters = unescape(reference.group())
        except ValueError:
            # Python reads no number of more than 4,300 digits.
            return None
        if not characters.strip(COLLAPSIBLE_WHITESPACE):
            return None
        before = value[position : reference.start()]
        text.extend((before, characters))
        # A reference to two characters is written with the first.
        sources.extend((*before, reference.group(), *([""] * (len(characters) - 1))))
        position = reference.end()
    text.append(value[position:])
    sources.extend(value[position:])
    return "".join(text), sources


def write_attribute_references(laid_out: str, text: str, sources: list[str]) -> str | None:
    """Write each character of a value laid out anew the way it was written.

    None if more than the whitespace between tokens has changed.
    """
    written: list[str] = []
    position = 0
    for character in laid_out:
        if character in COLLAPSIBLE_WHITESPACE:
            written.append(character)
            continue
        while text[position : position + 1] and text[position] in COLLAPSIBLE_WHITESPACE:
            position += 1
        if text[position : position + 1] != character:
            return None
        written.append(sources[position])
        position += 1
    if text[position:].strip(COLLAPSIBLE_WHITESPACE):
        return None
    value = "".join(written)
    # Without the space after it, `&#x28 a` is read as `&#x28a`.
    reread = read_attribute_references(value)
    return value if reread is not None and reread[0] == laid_out else None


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
