from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Final

COLLAPSIBLE_WHITESPACE: Final = " \t\n\r\f"

HTML_TAG_NAMES: Final = frozenset((
    "a",
    "abbr",
    "acronym",
    "address",
    "applet",
    "area",
    "article",
    "aside",
    "audio",
    "b",
    "base",
    "basefont",
    "bdi",
    "bdo",
    "bgsound",
    "big",
    "blink",
    "blockquote",
    "body",
    "br",
    "button",
    "canvas",
    "caption",
    "center",
    "cite",
    "code",
    "col",
    "colgroup",
    "command",
    "content",
    "data",
    "datalist",
    "dd",
    "del",
    "details",
    "dfn",
    "dialog",
    "dir",
    "div",
    "dl",
    "dt",
    "element",
    "em",
    "embed",
    "fieldset",
    "figcaption",
    "figure",
    "font",
    "footer",
    "form",
    "frame",
    "frameset",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "head",
    "header",
    "hgroup",
    "hr",
    "html",
    "i",
    "iframe",
    "image",
    "img",
    "input",
    "ins",
    "isindex",
    "kbd",
    "keygen",
    "label",
    "legend",
    "li",
    "link",
    "listing",
    "main",
    "map",
    "mark",
    "marquee",
    "math",
    "menu",
    "menuitem",
    "meta",
    "meter",
    "multicol",
    "nav",
    "nextid",
    "nobr",
    "noembed",
    "noframes",
    "noscript",
    "object",
    "ol",
    "optgroup",
    "option",
    "output",
    "p",
    "param",
    "picture",
    "plaintext",
    "pre",
    "progress",
    "q",
    "rb",
    "rbc",
    "rp",
    "rt",
    "rtc",
    "ruby",
    "s",
    "samp",
    "script",
    "search",
    "section",
    "select",
    "selectedcontent",
    "shadow",
    "slot",
    "small",
    "source",
    "spacer",
    "span",
    "strike",
    "strong",
    "style",
    "sub",
    "summary",
    "sup",
    "svg",
    "table",
    "tbody",
    "td",
    "template",
    "textarea",
    "tfoot",
    "th",
    "thead",
    "time",
    "title",
    "tr",
    "track",
    "tt",
    "u",
    "ul",
    "var",
    "video",
    "wbr",
    "xmp",
))

HTML_INLINE_ELEMENTS: Final = frozenset((
    "a",
    "abbr",
    "acronym",
    "b",
    "bdi",
    "bdo",
    "big",
    "cite",
    "code",
    "data",
    "del",
    "dfn",
    "em",
    "font",
    "i",
    "ins",
    "kbd",
    "mark",
    "q",
    "s",
    "samp",
    "small",
    "span",
    "strong",
    "sub",
    "sup",
    "time",
    "u",
    "var",
))

HTML_ATOMIC_INLINE_ELEMENTS: Final = frozenset((
    "audio",
    "button",
    "canvas",
    "embed",
    "iframe",
    "img",
    "input",
    "math",
    "meter",
    "object",
    "progress",
    "select",
    "svg",
    "textarea",
    "video",
))

HTML_TRANSPARENT_BOX_ELEMENTS: Final = frozenset(("label", "output", "picture"))

HTML_INLINE_LEVEL_ELEMENTS: Final = (
    HTML_INLINE_ELEMENTS | HTML_ATOMIC_INLINE_ELEMENTS | HTML_TRANSPARENT_BOX_ELEMENTS
)

HTML_VOID_ELEMENTS: Final = frozenset((
    "area",
    "base",
    "basefont",
    "bgsound",
    "br",
    "col",
    "command",
    "embed",
    "frame",
    "hr",
    "image",
    "img",
    "input",
    "isindex",
    "keygen",
    "link",
    "menuitem",
    "meta",
    "nextid",
    "param",
    "source",
    "track",
    "wbr",
))

HTML_RAW_TEXT_ELEMENTS: Final = frozenset(("script", "style", "textarea", "title"))

HTML_LOWERCASE_ATTRIBUTE_NAMES: Final = frozenset((
    "alt",
    "class",
    "height",
    "id",
    "lang",
    "media",
    "src",
    "srcset",
    "style",
    "title",
    "width",
))

HTML_ARIA_ATTRIBUTE_NAMES: Final = frozenset((
    "aria-activedescendant",
    "aria-atomic",
    "aria-autocomplete",
    "aria-braillelabel",
    "aria-brailleroledescription",
    "aria-busy",
    "aria-checked",
    "aria-colcount",
    "aria-colindex",
    "aria-colindextext",
    "aria-colspan",
    "aria-controls",
    "aria-current",
    "aria-describedby",
    "aria-description",
    "aria-details",
    "aria-disabled",
    "aria-dropeffect",
    "aria-errormessage",
    "aria-expanded",
    "aria-flowto",
    "aria-grabbed",
    "aria-haspopup",
    "aria-hidden",
    "aria-invalid",
    "aria-keyshortcuts",
    "aria-label",
    "aria-labelledby",
    "aria-level",
    "aria-live",
    "aria-modal",
    "aria-multiline",
    "aria-multiselectable",
    "aria-orientation",
    "aria-owns",
    "aria-placeholder",
    "aria-posinset",
    "aria-pressed",
    "aria-readonly",
    "aria-relevant",
    "aria-required",
    "aria-roledescription",
    "aria-rowcount",
    "aria-rowindex",
    "aria-rowindextext",
    "aria-rowspan",
    "aria-selected",
    "aria-setsize",
    "aria-sort",
    "aria-valuemax",
    "aria-valuemin",
    "aria-valuenow",
    "aria-valuetext",
))

# The roles ARIA defines for authors, together with those DPUB-ARIA and
# GRAPHICS-ARIA add. The abstract roles are left out: the specification
# says they exist to build the ontology and must not be written in markup.
HTML_ARIA_ROLE_NAMES: Final = frozenset((
    "alert",
    "alertdialog",
    "application",
    "article",
    "associationlist",
    "associationlistitemkey",
    "associationlistitemvalue",
    "banner",
    "blockquote",
    "button",
    "caption",
    "cell",
    "checkbox",
    "code",
    "columnheader",
    "combobox",
    "comment",
    "complementary",
    "contentinfo",
    "definition",
    "deletion",
    "dialog",
    "directory",
    "doc-abstract",
    "doc-acknowledgments",
    "doc-afterword",
    "doc-appendix",
    "doc-backlink",
    "doc-biblioentry",
    "doc-bibliography",
    "doc-biblioref",
    "doc-chapter",
    "doc-colophon",
    "doc-conclusion",
    "doc-cover",
    "doc-credit",
    "doc-credits",
    "doc-dedication",
    "doc-endnote",
    "doc-endnotes",
    "doc-epigraph",
    "doc-epilogue",
    "doc-errata",
    "doc-example",
    "doc-footnote",
    "doc-foreword",
    "doc-glossary",
    "doc-glossref",
    "doc-index",
    "doc-introduction",
    "doc-noteref",
    "doc-notice",
    "doc-pagebreak",
    "doc-pagefooter",
    "doc-pageheader",
    "doc-pagelist",
    "doc-part",
    "doc-preface",
    "doc-prologue",
    "doc-pullquote",
    "doc-qna",
    "doc-subtitle",
    "doc-tip",
    "doc-toc",
    "document",
    "emphasis",
    "feed",
    "figure",
    "form",
    "generic",
    "graphics-document",
    "graphics-object",
    "graphics-symbol",
    "grid",
    "gridcell",
    "group",
    "heading",
    "image",
    "img",
    "insertion",
    "link",
    "list",
    "listbox",
    "listitem",
    "log",
    "main",
    "mark",
    "marquee",
    "math",
    "menu",
    "menubar",
    "menuitem",
    "menuitemcheckbox",
    "menuitemradio",
    "meter",
    "navigation",
    "none",
    "note",
    "option",
    "paragraph",
    "presentation",
    "progressbar",
    "radio",
    "radiogroup",
    "region",
    "row",
    "rowgroup",
    "rowheader",
    "scrollbar",
    "search",
    "searchbox",
    "separator",
    "slider",
    "spinbutton",
    "status",
    "strong",
    "subscript",
    "suggestion",
    "superscript",
    "switch",
    "tab",
    "table",
    "tablist",
    "tabpanel",
    "term",
    "textbox",
    "time",
    "timer",
    "toolbar",
    "tooltip",
    "tree",
    "treegrid",
    "treeitem",
))

# A tag whose name a template expression writes, as in "<{{ tag }}>". The
# tokenizer reads one as a tag, so the indenter has to know it too, or the
# element's contents are left at the level of the tag that holds them.
TEMPLATE_TAG_NAME: Final = r"\{\{(?:(?!\}\}).)*\}\}|\$\{[^{}]*\}"

# The last alternative of a search for template comments: it steps over a
# "{{ }}" or "{% %}" tag whole without matching it, so a "{#" written in
# one, as in {{ "{# x" }}, opens no comment. A tag ends at its first
# closing delimiter, as django's does, and gives up at the next opening
# one, so an unclosed tag costs a short look ahead, not the rest of the
# file.
SKIP_TEMPLATE_TAG: Final = (
    r"\{\{(?:(?!\}\}|\{[{%]).)*\}\}(*SKIP)(*FAIL)"
    r"|\{%(?:(?!%\}|\{[{%]).)*%\}(*SKIP)(*FAIL)"
)


def _template_comment(opening: str, closing: str) -> str:
    """Match a comment up to its first closing delimiter.

    An opener in it is text. Reading on past any number of them would read a
    run of comments never closed again from each one, so two are the limit.
    """
    return rf"(?:{opening}(?:(?!{closing}|{opening}).)*+){{1,3}}+{closing}"


# A Handlebars or Go comment.
TEMPLATE_COMMENT: Final = "|".join((
    _template_comment(r"\{\{~?!--", r"--~?\}\}"),
    _template_comment(r"\{\{~?!(?!--)", r"\}\}"),
    _template_comment(r"\{\{-?\s*/\*", r"\*/\s*-?\}\}"),
))

# A "{{ }}" tag read whole, its strings included, and what follows its "{{". An
# escaped quote outside a string opens none.
TEMPLATE_EXPRESSION_REST: Final = (
    r"""(?:"(?:\\.|[^"\\])*+"|'(?:\\.|[^'\\])*+'|\\["']|(?!\}\}|\{\{).)*+\}\}"""
)
TEMPLATE_EXPRESSION: Final = rf"\{{\{{{TEMPLATE_EXPRESSION_REST}"

# A template tag read whole, its strings included, so neither a quote nor a
# ">" written in one, as in "{{ "a > b" }}", is read as the html around it.
# A closer in a string does not end it; a quote left open is a character, and
# so is every quote in a Handlebars or Go comment.
# Each tag gives up at the next opener of its kind, which keeps a run of
# unclosed ones linear. Free of spaces and "#", for verbose patterns.
TEMPLATE_TAG_WHOLE: Final = (
    rf"{TEMPLATE_COMMENT}|{TEMPLATE_EXPRESSION}"
    r"""|\{%(?:"(?:\\.|[^"\\])*+"|'(?:\\.|[^'\\])*+'|\\["']|(?!%\}|\{%).)*+%\}"""
    r"""|\{\#(?:(?!\#\}|\{\#).)*+\#\}"""
)

# A quoted attribute value, with the template tags in it read whole, so a
# quote or ">" inside one, as in value="{{ _("it's") }}", does not end it.
QUOTED_ATTRIBUTE_VALUE: Final = (
    rf"""\"(?:[^\"{{]++|{TEMPLATE_TAG_WHOLE}|\{{)*+\""""
    rf"""|'(?:[^'{{]++|{TEMPLATE_TAG_WHOLE}|\{{)*+'"""
)

# A "<" that starts another tag, as the tokenizer reads one. Outside a quoted
# value or a template tag it ends an opening tag that was never closed: read
# on, that tag ran to the end of the file again from every tag after it.
TAG_START: Final = r"<[a-zA-Z/!]"

# An opening tag's attributes up to its ">", with each quoted value, template
# tag and braced run, as in Vue's `:a="{b}"` or Svelte's `{() => a > b}`, read
# whole and never again in another way. `{%a%}` is both a template tag and a
# braced run, and retrying one as the other made a long tag quadratic.
TAG_ATTRIBUTES: Final = (
    rf"""(?:{QUOTED_ATTRIBUTE_VALUE}|{TEMPLATE_TAG_WHOLE}"""
    rf"""|\{{(?:(?!{TAG_START})[^}}])*+\}}|(?!{TAG_START})[^'">{{}}])*+"""
)

# What stands for the name of a trans tag of Jinja or Twig while the formatter works,
# if the block is to stay as written. Django's trans tag has no end tag, so by its
# name alone it would seem to open a block. The "t" is a noncharacter.
KEPT_TRANS: Final = "\ufdd2rans"
# What stands for a line break in the end tag of such a block, or the lines after it
# would seem to be in the block.
KEPT_LINE_BREAK: Final = "\ufdd3"
# What stands for each character in a CDATA section while the formatter works.
KEPT_CDATA: Final = "\ufdd4"
# What stands for each letter but the first in the name of an element that Chameleon
# closes and HTML does not, as `<pre />`. It is a letter, so the name is still one.
HELD_NAME_LETTER: Final = "\ua7f7"
HELD_ELEMENT_NAME: Final = rf"[pst]{HELD_NAME_LETTER}+"
# The length of the name, another for each of them, tells which one it was.
HELD_ELEMENTS: Final = MappingProxyType({
    len(name): name for name in ("pre", "script", "style", "textarea")
})

TEMPLATE_TAGS_WITH_QUOTED_ARGUMENTS: Final = r"trans(?:late)?|with|extends|include|now"

TEMPLATE_TAGS_WITH_QUOTED_CONDITIONS: Final = r"if|elif|elsif|unless"
