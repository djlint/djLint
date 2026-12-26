"""Test nunjucks functions.

uv run pytest tests/test_nunjucks/test_functions.py
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from djlint.reformat import formatter
from tests.conftest import config_builder, printer

if TYPE_CHECKING:
    from typing import Any

test_data = [
    pytest.param(
        ("{{ myfunc({\n  bar: {\n    baz: {\n      cux: 1\n    }\n  }\n})}}"),
        ('{{ myfunc({"bar": {"baz": {"cux": 1}}}) }}\n'),
        ({}),
        id="long line",
    ),
    pytest.param(
        ('<span class="nav">{{ _("Orders (Selling)") }}</span>'),
        ('<span class="nav">{{ _("Orders (Selling)") }}</span>\n'),
        ({}),
        id="test quoting",
    ),
    pytest.param(
        ('{{ item.split("/")[1] }}\n{{ item.split("/").123 }}\n{{ item.split("/").bar }}'),
        ('{{ item.split("/")[1] }}\n{{ item.split("/").123 }}\n{{ item.split("/").bar }}\n'),
        ({}),
        id="test index (issue 704)",
    ),
    pytest.param(
        ("{{ url('foo').foo }}"),
        ('{{ url("foo").foo }}\n'),
        ({}),
        id="function call attribute access (issue 704)",
    ),
    pytest.param(
        ("{{ url('foo').foo().bar[1] }}"),
        ('{{ url("foo").foo().bar[1] }}\n'),
        ({}),
        id="function call attribute access multiple (issue 704)",
    ),
    pytest.param(
        ("{{ myfunc({\n  bar: {\n    baz: {\n      cux: 1\n    }\n  }\n})}}"),
        ("{{ myfunc({\n    bar: {\n        baz: {\n            cux: 1\n        }\n    }\n})}}\n"),
        ({"no_function_formatting": True}),
        id="disabled",
    ),
    pytest.param(
        ("{{ myfunc({\n  bar: {\n    baz: {\n      cux: 1\n    }\n  }\n})}}"),
        (
            "{{ myfunc({\n"
            '    "bar": {\n'
            '        "baz": {\n'
            '            "cux": 1\n'
            "        }\n"
            "    }\n"
            "}) }}\n"
        ),
        ({"max_line_length": 1}),
        id="short line",
    ),
    pytest.param(
        ("<div>{{ myfunc({\n  bar: {\n    baz: {\n      cux: 1\n    }\n  }\n})}}</div>"),
        (
            "<div>\n"
            "    {{ myfunc({\n"
            '        "bar": {\n'
            '            "baz": {\n'
            '                "cux": 1\n'
            "            }\n"
            "        }\n"
            "    }) }}\n"
            "</div>\n"
        ),
        ({"max_line_length": 1}),
        id="nested",
    ),
    pytest.param(
        ("{{ myfunc({\n  bar: {\n    baz: {\n      cux: 1\n    }\n  }\n})}"),
        ("{{ myfunc({\n    bar: {\n        baz: {\n            cux: 1\n        }\n    }\n})}\n"),
        ({}),
        id="broken",
    ),
    pytest.param(
        (
            "<div>\n"
            "    {{ apos.singleton(data.global, 'footerHead', {\n"
            "        toolbar: ['Styles', 'Bold'],\n"
            "        styles: [\n"
            "            {\n"
            "                name: 'footerHead',\n"
            "                element: 'div'\n"
            "            }\n"
            "        ]\n"
            "    }) }}\n"
            "</div>\n"
        ),
        (
            "<div>\n"
            "    {{ apos.singleton(data.global, 'footerHead', {\n"
            "        toolbar: ['Styles', 'Bold'],\n"
            "        styles: [\n"
            "            {\n"
            "                name: 'footerHead',\n"
            "                element: 'div'\n"
            "            }\n"
            "        ]\n"
            "    }) }}\n"
            "</div>\n"
        ),
        ({}),
        id="issue 808 non json args keep indent (issue 808)",
    ),
    pytest.param(
        ("{{ url(object) }}"),
        ("{{ url(object) }}\n"),
        ({}),
        id="function param is python keyword (issue 756)",
    ),
    pytest.param(
        ("{{ _expand_attrs(kwargs) }}"),
        ("{{ _expand_attrs(kwargs) }}\n"),
        ({}),
        id="function param named kwargs",
    ),
    pytest.param(
        ('{{ url("a\u2028b", x) }}'),
        ('{{ url("a\u2028b", x) }}\n'),
        ({}),
        id="a line separator in an argument is content",
    ),
    pytest.param(
        ('{{ url("a\u2029b", x) }}'),
        ('{{ url("a\u2029b", x) }}\n'),
        ({}),
        id="and so is a paragraph separator",
    ),
    pytest.param(
        ("{{ _(name, 'a )') }}\n{{ f(x, \" ) \") }}\n{{ f(g(1), ' )') }}\n"),
        ("{{ _(name, 'a )') }}\n{{ f(x, \" ) \") }}\n{{ f(g(1), ' )') }}\n"),
        ({}),
        id="a parenthesis in a later string is content",
    ),
    pytest.param(
        ("{{ f('it\\'s )') }}\n{{ f(x, \"it's )\") }}\n"),
        ('{{ f("it\'s )") }}\n{{ f(x, "it\'s )") }}\n'),
        ({}),
        id="and so is one after a quote in a string",
    ),
    pytest.param(
        ("{{ f({'a': ' )'}) }}\n{{ f([' ( ', ' )']) }}\n"),
        ('{{ f({"a": " )"}) }}\n{{ f([" ( ", " )"]) }}\n'),
        ({}),
        id="and so is one in data",
    ),
    pytest.param(
        ("{{ f( it's ) }}\n"),
        ("{{ f(it's) }}\n"),
        ({}),
        id="a quote that is never closed starts no string",
    ),
    pytest.param(
        ("{{ f( it's ) }} Sam's text ) }}\n{{ f( it's ) }} users' text ) }}\n"),
        ("{{ f(it's) }} Sam's text ) }}\n{{ f(it's) }} users' text ) }}\n"),
        ({}),
        id="nor does one that only a quote in the text after the tag follows",
    ),
    pytest.param(
        ('{{ f( x, "a }} )" ) }}\n'),
        ('{{ f(x, "a }} )") }}\n'),
        ({}),
        id="a string may hold the end of a tag",
    ),
    pytest.param(
        ("{{ f(\"a )\"in xs) }}\n{{ f(x, 'a )'in xs) }}\n{{ f(x in'a )') }}\n"),
        ("{{ f(\"a )\"in xs) }}\n{{ f(x, 'a )'in xs) }}\n{{ f(x in'a )') }}\n"),
        ({}),
        id="a keyword may touch a string",
    ),
]


@pytest.mark.parametrize(("source", "expected", "args"), test_data)
def test_base(source: str, expected: str, args: dict[str, Any]) -> None:
    args["profile"] = "nunjucks"
    output = formatter(config_builder(args), source)

    printer(expected, source, output)
    assert expected == output
