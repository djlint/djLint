"""What the statements of a Chameleon template say about its tags.

Chameleon's statements are attributes. `tal:attributes="alt title"` writes an
attribute the tag does not show, `tal:replace` puts something else in the
place of the element, and what is in an element with a `tal:content` is only
an example. The rules read the tags as they are written, so a finding that
such a statement may make untrue is left out.

Chameleon reads tags as XML does, so `<pre tal:content="text" />` is a whole
element, while in HTML what follows it would be its text.
"""

from __future__ import annotations

import sys
from bisect import bisect_left, bisect_right
from functools import lru_cache
from types import MappingProxyType
from typing import TYPE_CHECKING, final

import regex as re

from djlint.const import HELD_ELEMENT_NAME, HELD_NAME_LETTER, HTML_VOID_ELEMENTS
from djlint.formatter.tokenizer import tokenize_attributes
from djlint.helpers import tokenize_markup
from djlint.patterns import compile_pattern

if sys.version_info >= (3, 13):  # pragma: >=3.13 cover
    from typing import NamedTuple
else:  # pragma: <3.13 cover
    from typing_extensions import NamedTuple

if TYPE_CHECKING:
    from typing import Final

    from djlint.formatter.tokenizer import TagToken

# An element without an end tag whose name makes the text after it its own. A
# letter no name has stands in for all of its name but the first, so that the
# length, which is another for each of them, tells which one it was.
_CLOSED_ELEMENT_PATTERN: Final = compile_pattern(
    r"""<\K(?:pre|script|style|textarea)
        (?=(?:\s(?:[^"'<>/]|"[^"]*+"|'[^']*+'|/(?!>))*+)?/>)""",
    re.X,
)
_HELD_NAME_PATTERN: Final = compile_pattern(rf"<\K{HELD_ELEMENT_NAME}")
_ELEMENTS_BY_LENGTH: Final = MappingProxyType({
    len(name): name for name in ("pre", "script", "style", "textarea")
})
# The attributes each rule judges. One that judges only the element itself has
# none, and is wrong only when the element is not in the page.
_JUDGED: Final = MappingProxyType({
    "H006": frozenset(("height", "width")),
    "H013": frozenset(("alt",)),
    "H019": frozenset(("action", "href")),
    "H020": frozenset(),
    "H021": frozenset(),
    "H022": frozenset(("action", "data-url", "href", "src", "srcset", "url")),
    "H024": frozenset(("rel", "type")),
    "H026": frozenset(("class", "id")),
    "H029": frozenset(("method",)),
    "H033": frozenset(("action",)),
    "H036": frozenset(),
    "H043": frozenset(("type",)),
    "H044": frozenset(),
    "H045": frozenset(("aria-label", "aria-labelledby", "title")),
    "H046": frozenset(("tabindex",)),
    "H047": frozenset((
        "aria-hidden",
        "contenteditable",
        "controls",
        "disabled",
        "hidden",
        "href",
        "inert",
        "tabindex",
        "type",
    )),
    "H048": frozenset(),
    "H049": frozenset(("content", "name")),
    "H050": frozenset(),
    "H051": frozenset(("role",)),
    "H052": frozenset(("content", "http-equiv")),
    "H053": frozenset(("id",)),
    "H054": frozenset(("href", "type")),
    "H055": frozenset(("lang",)),
    "H056": frozenset(("src",)),
    "H057": frozenset(("muted",)),
})
_NAMESPACES: Final = frozenset(("metal", "tal"))
# A statement after which the tag itself may not be in the page.
_TAKES_TAG_AWAY: Final = frozenset((
    "metal:extend-macro",
    "metal:use-macro",
    "tal:omit-tag",
    "tal:replace",
))
# A statement whose element may be missing, or stand in another page than the rest.
_CONDITIONAL: Final = frozenset((
    "metal:define-macro",
    "metal:define-slot",
    "metal:fill-slot",
    "tal:case",
    "tal:condition",
))
_HOLDS_AN_EXAMPLE: Final = frozenset(("metal:use-macro", "tal:content", "tal:replace"))
# What is in the page even if the element around it holds only an example: the
# slot that `metal:use-macro` fills, and a macro another template uses.
_IS_USED_ALONE: Final = frozenset(("metal:define-macro", "metal:fill-slot"))
# A ";" ends a part of a `tal:attributes`, and ";;" is one in an expression.
_PART_END_PATTERN: Final = compile_pattern(r"(?<!;);(?!;)")
# A part with no name, as in `tal:attributes="attrs"`, is a dict of attributes.
_WRITTEN_NAME_PATTERN: Final = compile_pattern(r"\s*([-.:\w@]*[-\w])\s+\S")
# What puts markup of its own into the page, other than text.
_UNSEEN_MARKUP_PATTERN: Final = compile_pattern(r"\bstructure\b|\bmetal:|\$\{")
_TEXT_ELEMENTS: Final = frozenset(("script", "style", "title"))


def _held_name(match: re.Match[str]) -> str:
    name = match.group()
    return name[0] + HELD_NAME_LETTER * (len(name) - 1)


def hold_closed_elements(html: str) -> str:
    """Rename `<pre />` and the like, so that what follows is not read as their text."""
    return _CLOSED_ELEMENT_PATTERN.sub(_held_name, html)


def restore_closed_elements(html: str) -> str:
    """Give the elements `hold_closed_elements` renamed their names back."""
    return _HELD_NAME_PATTERN.sub(
        lambda match: _ELEMENTS_BY_LENGTH.get(len(match.group()), match.group()), html
    )


@final
class _Tag(NamedTuple):
    """An opening tag, and what the statements on it and around it decide."""

    start: int
    end: int
    # The attributes a statement writes, or None when they are not known.
    written: frozenset[str] | None
    # Whether the tag is in the page whenever the elements around it are.
    is_kept: bool
    # Whether the tag of an element around it may be left out.
    is_unwrapped: bool
    # Whether the element may be missing while its parent is in the page.
    is_conditional: bool
    # The span of the innermost element with a condition that holds it. What is in
    # the same one, or in one around it, is in the page whenever the tag is.
    condition: list[int]


@final
class _Around(NamedTuple):
    """What the elements around a tag decide."""

    is_example: bool
    is_unwrapped: bool
    is_conditional: bool
    condition: list[int]


def _statements(html: str, token: TagToken) -> dict[str, str]:
    """The TAL and METAL statements of a tag, by name.

    On an element of theirs, as `<tal:block condition="a">`, they need no prefix.
    """
    if token.name_end == token.attributes_end:
        return {}
    namespace = token.name.partition(":")[0].lower()
    statements: dict[str, str] = {}
    for attribute in tokenize_attributes(html, token.name_end, token.attributes_end):
        name = attribute.name.lower()
        if ":" not in name and namespace in _NAMESPACES:
            name = f"{namespace}:{name}"
        if name.startswith(("tal:", "metal:")):
            statements[name] = html[attribute.value_start : attribute.value_end]
    return statements


def _written_attributes(statement: str) -> frozenset[str] | None:
    names: set[str] = set()
    for part in _PART_END_PATTERN.split(statement):
        if not part.strip():
            continue
        name = _WRITTEN_NAME_PATTERN.match(part)
        if name is None:
            return None
        names.add(name.group(1).lower())
    return frozenset(names)


@lru_cache(maxsize=1)
def _tags(html: str) -> tuple[_Tag, ...]:
    """The opening tags of a template, in the order they are written."""
    tags: list[_Tag] = []
    around = _Around(
        is_example=False, is_unwrapped=False, is_conditional=False, condition=[0, len(html)]
    )
    opened: list[tuple[str, _Around]] = []
    # How many elements of each name are open, so that a closing tag of none
    # does not look through all the others.
    open_names: dict[str, int] = {}

    for token in tokenize_markup(html):
        name = token.name.lower()
        if token.declaration:
            continue
        if token.closing:
            if open_names.get(name):
                closed = ""
                while closed != name:
                    condition = around.condition
                    closed, around = opened.pop()
                    open_names[closed] -= 1
                    if condition is not around.condition:
                        condition[1] = token.start
            continue

        statements = _statements(html, token)
        names = statements.keys()
        has_condition = not _CONDITIONAL.isdisjoint(names)
        condition = [token.start, len(html)] if has_condition else around.condition
        taken_away = not _TAKES_TAG_AWAY.isdisjoint(names)
        is_used_alone = not _IS_USED_ALONE.isdisjoint(names)
        is_example = around.is_example and not is_used_alone
        is_unwrapped = around.is_unwrapped and not is_used_alone
        tags.append(
            _Tag(
                start=token.start,
                end=token.end,
                written=_written_attributes(statements.get("tal:attributes", "")),
                is_kept=not (is_example or taken_away),
                is_unwrapped=is_unwrapped,
                is_conditional=has_condition or around.is_conditional,
                condition=condition,
            )
        )
        if token.self_closing or name in HTML_VOID_ELEMENTS:
            if has_condition:
                condition[1] = token.end
            continue
        opened.append((name, around))
        open_names[name] = open_names.get(name, 0) + 1
        around = _Around(
            is_example=is_example or not _HOLDS_AN_EXAMPLE.isdisjoint(names),
            is_unwrapped=is_unwrapped or taken_away,
            # `<tal:block condition="a">` is no element of the page.
            is_conditional=name.startswith(("tal:", "metal:"))
            and (has_condition or around.is_conditional),
            condition=condition,
        )
    return tuple(tags)


def _tag_at(html: str, position: int) -> _Tag | None:
    tags = _tags(html)
    index = bisect_right(tags, position, key=lambda tag: tag.start) - 1
    return tags[index] if index >= 0 and position < tags[index].end else None


def id_condition(html: str, position: int) -> tuple[int, int] | None:
    """The span of the element whose condition decides if the id of a tag is in the page.

    Two ids whose spans overlap are in one page at least once. None when the
    page may have another id than the tag shows.
    """
    tag = _tag_at(html, position)
    if tag is None:
        return 0, len(html)
    if not tag.is_kept or tag.written is None or "id" in tag.written:
        return None
    return tag.condition[0], tag.condition[1]


def _token_start(token: TagToken) -> int:
    return token.start


def _may_write_into_head(html: str, start: int) -> bool:
    """Whether the head after a position may hold more than what is written in it."""
    text_start = start
    element = ""
    tokens = tokenize_markup(html)
    for index in range(bisect_left(tokens, start, key=_token_start), len(tokens)):
        token = tokens[index]
        name = token.name.lower()
        if element not in _TEXT_ELEMENTS and _UNSEEN_MARKUP_PATTERN.search(
            html, text_start, token.start
        ):
            return True
        if name in {"body", "html"} or (name == "head" and token.closing):
            return False
        # An expression in an attribute writes no element.
        written = html[token.start : token.end].replace("${", "")
        if name not in _TEXT_ELEMENTS and _UNSEEN_MARKUP_PATTERN.search(written):
            return True
        text_start = token.end
        element = "" if token.closing else name
    return False


def _is_whole_document(html: str, code: str, tag: _Tag) -> bool:
    """Whether the html element is a page of its own that shows all a rule looks for.

    Most templates write one for an editor to show, while the page comes from
    the macro that `metal:use-macro` names, or only the macros in it are used.
    """
    if not tag.is_kept or tag.written is None or (code == "H005" and "lang" in tag.written):
        return False
    if html.find("define-macro", tag.end) >= 0 and "define-macro" not in html[tag.start : tag.end]:
        return False
    return code in {"H005", "H007"} or not _may_write_into_head(html, tag.end)


def is_certain(html: str, code: str, position: int) -> bool:
    """Whether a finding is true whatever the statements of the template write."""
    if code == "H042":
        # The id a label names may be in markup that comes from elsewhere.
        return not _UNSEEN_MARKUP_PATTERN.search(html) and all(
            tag.written is not None and tag.written.isdisjoint(("for", "id")) for tag in _tags(html)
        )
    tag = _tag_at(html, position)
    if tag is None:
        return True
    if code in {"H005", "H007", "H016", "H030"}:
        return _is_whole_document(html, code, tag)
    judged = _JUDGED.get(code)
    if judged is None:
        return True
    if code == "H054" and tag.is_unwrapped:
        return False
    if code == "H044" and tag.is_conditional:
        return False
    return tag.is_kept and tag.written is not None and tag.written.isdisjoint(judged)
