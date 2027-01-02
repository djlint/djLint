"""Test that the chameleon profile keeps Chameleon's syntax working.

uv run pytest tests/test_chameleon/test_chameleon.py
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from djlint.reformat import formatter
from djlint.src import has_pragma
from tests.conftest import config_builder, printer

if TYPE_CHECKING:
    from typing import Any

test_data = [
    pytest.param(
        (
            "<ul>\n"
            '<tal:block repeat="item items">\n'
            '<li tal:condition="item">${item.title}</li>\n'
            "</tal:block>\n"
            "</ul>\n"
            '<metal:slot define-slot="main">\n'
            "text\n"
            "</metal:slot>\n"
        ),
        (
            "<ul>\n"
            '    <tal:block repeat="item items">\n'
            '        <li tal:condition="item">${item.title}</li>\n'
            "    </tal:block>\n"
            "</ul>\n"
            '<metal:slot define-slot="main">\n'
            "    text\n"
            "</metal:slot>\n"
        ),
        ({}),
        id="the lines in a tal or metal element are indented",
    ),
    pytest.param(
        ('<p>one<tal:b content="x"/>two <tal:block condition="x">three</tal:block>four</p>\n'),
        (
            "<p>\n"
            '    one<tal:b content="x" />two <tal:block condition="x">three</tal:block>four\n'
            "</p>\n"
        ),
        ({}),
        id="a tal element in text gets no spaces around it",
    ),
    pytest.param(
        (
            '<tal:block define="title context.title" condition="some_long_condition(context)"'
            ' repeat="item some.long.iterable">\n<p>${item}</p>\n</tal:block>\n'
        ),
        (
            '<tal:block define="title context.title"\n'
            '           condition="some_long_condition(context)"\n'
            '           repeat="item some.long.iterable">\n'
            "    <p>${item}</p>\n"
            "</tal:block>\n"
        ),
        ({}),
        id="the long attributes of a tal element are spread",
    ),
    pytest.param(
        (
            '<a tal:attributes="href item.url;\n'
            "                   title 'a;;  b'\">a</a>\n"
            "<p tal:define=\"x 'a  b'\">${structure: '{{%s}}  b' % x if x > 1 else \"&copy;\"}</p>\n"
        ),
        (
            '<a tal:attributes="href item.url;\n'
            "                   title 'a;;  b'\">a</a>\n"
            "<p tal:define=\"x 'a  b'\">${structure: '{{%s}}  b' % x if x > 1 else \"&copy;\"}</p>\n"
        ),
        ({}),
        id="expressions stay as written",
    ),
    pytest.param(
        ('<p class="${\'a  b\'}  c" title=\'${"q"}\' id=${"i"}>a</p>\n'),
        ('<p class="${\'a  b\'} c" title=\'${"q"}\' id=${"i"}>a</p>\n'),
        ({}),
        id="a value with quotes in its expression keeps its own",
    ),
    pytest.param(
        ("""<p>${""} ${"{{foo}}"}</p>\n"""),
        ("""<p>${""} ${"{{foo}}"}</p>\n"""),
        ({}),
        id="an expression of only quotes",
    ),
    pytest.param(
        ("<p>${string:a} {{foo}}</p>\n<p>${'a' | string:a} ${x} {{foo}}</p>\n"),
        ("<p>${string:a} {{foo}}</p>\n<p>${'a' | string:a} ${x} {{foo}}</p>\n"),
        ({}),
        id="an expression that is text runs to the last brace",
    ),
    pytest.param(
        ('<p title="${string:a}" class="b  c">${string:a}</p>\n'),
        ('<p title="${string:a}" class="b c">${string:a}</p>\n'),
        ({}),
        id="an expression ends in its attribute value",
    ),
    pytest.param(
        ("<p>${x # a} {{foo}}\n{{foo}} } {{ foo }}</p>\n"),
        ("<p>\n    ${x # a} {{foo}}\n{{foo}} } {{ foo }}\n</p>\n"),
        ({}),
        id="a comment in an expression runs to the last brace",
    ),
    pytest.param(
        ("<div>\n<pre>${'a\nb'}</pre>\n</div>\n"),
        ("<div>\n    <pre>${'a\nb'}</pre>\n</div>\n"),
        ({}),
        id="the lines of an expression stay where they are",
    ),
    pytest.param(
        ('<p>${&quot;"&quot;a" }{{foo}}&quot;&quot;&quot;}</p>\n'),
        ('<p>${&quot;"&quot;a" }{{foo}}&quot;&quot;&quot;}</p>\n'),
        ({}),
        id="character references that quote a string of three quotes",
    ),
    pytest.param(
        ('<p title="${&quot;}{{foo}}&quot;}">${&#39;}{{foo}}&#x27;}</p>\n'),
        ('<p title="${&quot;}{{foo}}&quot;}">${&#39;}{{foo}}&#x27;}</p>\n'),
        ({}),
        id="character references that quote a string of an expression",
    ),
    pytest.param(
        ("<p class='${\"  \"}  a'>b</p>\n"),
        ("<p class='${\"  \"} a'>b</p>\n"),
        ({}),
        id="an expression of spaces",
    ),
    pytest.param(
        ("<div>\n<pre>$${(\na\n)}</pre>\n</div>\n"),
        ("<div>\n    <pre>$${(\na\n)}</pre>\n</div>\n"),
        ({}),
        id="the lines of an escaped expression are text",
    ),
    pytest.param(
        ("""<p>${ 5</p>\n<p>${"{{foo}}"}</p>\n"""),
        ("""<p>${ 5</p>\n<p>${"{{foo}}"}</p>\n"""),
        ({}),
        id="an expression after one that never ends",
    ),
    pytest.param(
        ("""<p  title="${a | string:{{b}}  ${c}}">${string:it's {{a}} ${b}}</p>\n"""),
        ("""<p title="${a | string:{{b}}  ${c}}">${string:it's {{a}} ${b}}</p>\n"""),
        ({}),
        id="an expression in one that is text",
    ),
    pytest.param(
        ("<div>\n<p>${string:a\n  b}</p>\n<pre>${string:a\nb}</pre>\n</div>\n"),
        (
            "<div>\n    <p>\n        ${string:a\n  b}\n    </p>\n"
            "    <pre>${string:a\nb}</pre>\n</div>\n"
        ),
        ({}),
        id="the lines of an expression that is text",
    ),
    pytest.param(
        ('<script type="text/javascript" src="a.js" />\n'),
        ('<script src="a.js" />\n'),
        ({}),
        id="the type of a script that closes itself",
    ),
    pytest.param(
        (
            "<div>\n"
            "<?python\n"
            "def f(x):\n"
            "    if x:\n"
            '        return "<div>"\n'
            "    return x\n"
            "?>\n"
            '<?python a = "<p>" ?>\n'
            "<p>${f(a)}</p>\n"
            "</div>\n"
        ),
        (
            "<div>\n"
            "    <?python\n"
            "def f(x):\n"
            "    if x:\n"
            '        return "<div>"\n'
            "    return x\n"
            "?>\n"
            '    <?python a = "<p>" ?>\n'
            "    <p>${f(a)}</p>\n"
            "</div>\n"
        ),
        ({}),
        id="a python block stays as written",
    ),
    pytest.param(
        (
            '<div><pre tal:content="x" /><textarea tal:content="y"/>'
            '<p>a</p></div>\n<script src="a" tal:attributes="src b"/>\n<div><p>b</p></div>\n'
        ),
        (
            "<div>\n"
            '    <pre tal:content="x" /><textarea tal:content="y" />\n'
            "    <p>a</p>\n"
            "</div>\n"
            '<script src="a" tal:attributes="src b" />\n'
            "<div>\n"
            "    <p>b</p>\n"
            "</div>\n"
        ),
        ({}),
        id="an element that closes itself does not hold what follows it",
    ),
    pytest.param(
        (
            "<script>\nvar a=${structure: json};\n</script>\n"
            '<script>\n<tal:x condition="x">var a=1;</tal:x>\n</script>\n'
            "<style>\na{color:${color}}\n</style>\n"
            "<script>var b=1;</script>\n"
        ),
        (
            "<script>var a=${structure: json};</script>\n"
            '<script>\n<tal:x condition="x">var a=1;</tal:x>\n</script>\n'
            "<style>a{color:${color}}</style>\n"
            "<script>\n"
            "    var b = 1;\n"
            "</script>\n"
        ),
        ({"format_js": True, "format_css": True}),
        id="a script or a style with template syntax is not beautified",
    ),
]


@pytest.mark.parametrize(("source", "expected", "args"), test_data)
def test_base(source: str, expected: str, args: dict[str, Any]) -> None:
    config = config_builder({"profile": "chameleon", **args})
    output = formatter(config, source)

    printer(expected, source, output)
    assert expected == output
    assert formatter(config, output) == output


def test_pragma() -> None:
    assert has_pragma(config_builder({"profile": "chameleon"}), "<!-- djlint:on -->\n")
