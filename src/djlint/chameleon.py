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

from djlint.const import HELD_ELEMENT_NAME, HELD_ELEMENTS, HELD_NAME_LETTER, HTML_VOID_ELEMENTS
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

# An element without an end tag whose name makes the text after it its own.
_CLOSED_ELEMENT_PATTERN: Final = compile_pattern(
    r"""<\K(?:pre|script|style|textarea)
        (?=(?:\s(?:[^"'<>/]|"[^"]*+"|'[^']*+'|/(?!>))*+)?/>)""",
    re.X,
)
_HELD_NAME_PATTERN: Final = compile_pattern(rf"<\K{HELD_ELEMENT_NAME}")
# The attributes each rule judges. One that judges only the element itself has
# none, and is wrong only when the element is not in the page.
_JUDGED: Final = MappingProxyType({
    "H006": frozenset(("height", "width")),
    "H013": frozenset(("alt",)),
    "H019": frozenset(("action", "data-url", "href")),
    "H020": frozenset(),
    "H021": frozenset(("style",)),
    "H022": frozenset(("action", "data-url", "href", "src", "srcset", "url")),
    "H024": frozenset(("rel", "type")),
    "H026": frozenset(("class", "id")),
    "H029": frozenset(("method",)),
    "H033": frozenset(("action",)),
    "H036": frozenset(),
    "H042": frozenset(("for",)),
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
    "tal:repeat",
))
_HOLDS_AN_EXAMPLE: Final = frozenset((
    "metal:extend-macro",
    "metal:use-macro",
    "tal:content",
    "tal:replace",
))
# A statement that puts something else into its element, if only after an error.
_FILLS: Final = frozenset(("tal:content", "tal:on-error"))
# What is in the page even if the element around it holds only an example: the
# slot that `metal:use-macro` fills, and a macro another template uses.
_IS_USED_ALONE: Final = frozenset(("metal:define-macro", "metal:fill-slot"))
# A ";" ends a part of a `tal:attributes`, unless it ends a character reference.
# ";;" is one in an expression.
_PART_PATTERN: Final = compile_pattern(r"(?:[^&;]++|&(?:\#?\w{1,8};)?+|;;)++")
# A part with no name, as in `tal:attributes="attrs"`, is a dict of attributes.
_WRITTEN_NAME_PATTERN: Final = compile_pattern(r"\s*([-.:\w@]*[-\w])\s+\S")
_ATTRIBUTE_NAME_PATTERN: Final = compile_pattern(r"[-.:\w]+")
_TEXT_ELEMENTS: Final = frozenset(("script", "style", "title"))
# Where the head ends, if only as the page goes on without its closing tag.
_HEAD_ENDS: Final = frozenset(("/head", "/html", "body", "html"))
_VIDEO_ENDS: Final = frozenset(("/video",))


def _held_name(match: re.Match[str]) -> str:
    name = match.group()
    return name[0] + HELD_NAME_LETTER * (len(name) - 1)


def hold_closed_elements(html: str) -> str:
    """Rename `<pre />` and the like, so that what follows is not read as their text."""
    return _CLOSED_ELEMENT_PATTERN.sub(_held_name, html)


def _name_held(match: re.Match[str]) -> str:
    return HELD_ELEMENTS.get(len(match.group()), match.group())


def restore_closed_elements(html: str) -> str:
    """Give the elements `hold_closed_elements` renamed their names back."""
    return _HELD_NAME_PATTERN.sub(_name_held, html)


def closed_element_spans(html: str) -> list[tuple[int, int]]:
    """Where the tags are that `hold_closed_elements` renamed."""
    return [
        token.span()
        for token in tokenize_markup(html)
        if token.self_closing and html.startswith(HELD_NAME_LETTER, token.name_start + 1)
    ]


@final
class _Tag(NamedTuple):
    """An opening tag, and what the statements on it and around it decide."""

    start: int
    end: int
    # The attributes a statement writes, or None when they are not known.
    written: frozenset[str] | None
    # Whether the tag is in the page whenever the elements around it are.
    is_kept: bool
    # Whether the element may be missing while its parent is in the page.
    is_conditional: bool
    # Whether only what is in the element is ever in the page.
    is_never_kept: bool
    # Whether a statement may put something else into the element.
    is_filled: bool
    defines_macro: bool
    # The span of the innermost element with a condition that holds it. What is in
    # the same one, or in one around it, is in the page whenever the tag is.
    condition: list[int]


@final
class _Around(NamedTuple):
    """What the elements around a tag decide."""

    is_example: bool
    is_conditional: bool
    condition: list[int]


def _statements(html: str, token: TagToken) -> dict[str, str]:
    """The statements of a tag that the rules ask about, by name.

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
        if name.startswith(("tal:", "metal:")) or name == "i18n:attributes":
            statements[name] = (
                ""
                if attribute.value_start is None
                else html[attribute.value_start : attribute.value_end]
            )
    return statements


def _written_attributes(statements: dict[str, str]) -> frozenset[str] | None:
    # A part of `i18n:attributes` is a name, and a message id after it or not.
    names = {
        part.split()[0].lower()
        for part in statements.get("i18n:attributes", "").split(";")
        if part.strip()
    }
    for part in _PART_PATTERN.findall(statements.get("tal:attributes", "")):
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
    around = _Around(is_example=False, is_conditional=False, condition=[0, len(html)])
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
        is_example = around.is_example and _IS_USED_ALONE.isdisjoint(names)
        tags.append(
            _Tag(
                start=token.start,
                end=token.end,
                written=_written_attributes(statements),
                is_kept=not (is_example or taken_away),
                is_conditional=has_condition or around.is_conditional,
                is_never_kept=not statements.get("tal:omit-tag", "-").strip(),
                is_filled=not _FILLS.isdisjoint(names),
                defines_macro="metal:define-macro" in names,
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


def is_never_kept(html: str, position: int) -> bool:
    """Whether the tag is never in the page, while what is in its element is."""
    tag = _tag_at(html, position)
    return tag is not None and tag.is_never_kept


def is_kept(html: str, position: int, attributes: frozenset[str] = frozenset()) -> bool:
    """Whether a tag is in the page with these attributes as it shows them.

    It is, unless an element around it with a condition is missing.
    """
    tag = _tag_at(html, position)
    return tag is None or _is_kept(tag, attributes)


def is_always_in_its_parent(html: str, position: int) -> bool:
    """Whether a tag is in the page whenever the element around it is."""
    tag = _tag_at(html, position)
    return tag is None or (tag.is_kept and not tag.is_conditional)


def _is_kept(tag: _Tag, attributes: frozenset[str]) -> bool:
    return tag.is_kept and (
        not attributes or (tag.written is not None and tag.written.isdisjoint(attributes))
    )


@lru_cache(maxsize=1)
def _unseen_elements(html: str) -> tuple[int, ...]:
    """Where the page may have an element that is not written there."""
    found: list[int] = []
    text_start = 0
    element = ""
    for token in tokenize_markup(html):
        name = token.name.lower()
        if element not in _TEXT_ELEMENTS and html.find("${", text_start, token.start) >= 0:
            found.append(text_start)
        if not token.closing:
            names = _statements(html, token).keys()
            if (
                name.startswith("metal:")
                or any(statement.startswith("metal:") for statement in names)
                or "tal:replace" in names
                or (name not in _TEXT_ELEMENTS and not _FILLS.isdisjoint(names))
            ):
                found.append(token.start)
        text_start = token.end
        element = "" if token.closing or token.self_closing else name
    if html.find("${", text_start) >= 0:
        found.append(text_start)
    return tuple(found)


@lru_cache(maxsize=2)
def _tags_named(html: str, names: frozenset[str]) -> tuple[int, ...]:
    return tuple(
        token.start
        for token in tokenize_markup(html)
        if (f"/{token.name}" if token.closing else token.name).lower() in names
    )


def _may_hold_more(html: str, start: int, ends: frozenset[str]) -> bool:
    """Whether an element not written there may be between a position and a tag that ends it."""
    unseen = _unseen_elements(html)
    index = bisect_left(unseen, start)
    if index == len(unseen):
        return False
    end_tags = _tags_named(html, ends)
    end_index = bisect_left(end_tags, start)
    return end_index == len(end_tags) or unseen[index] < end_tags[end_index]


@lru_cache(maxsize=1)
def _may_hold_another_id(html: str) -> bool:
    return bool(_unseen_elements(html)) or any(
        tag.written is None or not tag.written.isdisjoint(("for", "id")) for tag in _tags(html)
    )


@lru_cache(maxsize=1)
def _last_macro(html: str) -> int:
    return max((tag.start for tag in _tags(html) if tag.defines_macro), default=-1)


def _is_whole_document(html: str, code: str, tag: _Tag) -> bool:
    """Whether the html element is a page of its own that shows all a rule looks for.

    Most templates write one for an editor to show, while the page comes from
    the macro that `metal:use-macro` names, or only the macros in it are used.
    """
    if not _is_kept(tag, frozenset(("lang",) if code == "H005" else ())):
        return False
    if _last_macro(html) > tag.start and not tag.defines_macro:
        return False
    return code in {"H005", "H007"} or not (
        tag.is_filled or _may_hold_more(html, tag.end, _HEAD_ENDS)
    )


def is_certain(html: str, code: str, position: int) -> bool:
    """Whether a finding is true whatever the statements of the template write."""
    tag = _tag_at(html, position)
    if code == "H042" and _may_hold_another_id(html):
        return False
    if tag is None:
        return True
    if code in {"H005", "H007", "H016", "H030"}:
        return _is_whole_document(html, code, tag)
    if code == "H048":
        name = _ATTRIBUTE_NAME_PATTERN.match(html, position)
        return _is_kept(tag, frozenset((name.group().lower(),) if name else ()))
    if code == "H057" and _may_hold_more(html, tag.start, _VIDEO_ENDS):
        return False
    judged = _JUDGED.get(code)
    return judged is None or _is_kept(tag, judged)
