"""Test for JS/JSON attribute formatting.

--format-attribute-js-json
--format-attribute-js-json-pattern
--format-attribute-js-json-min-props

uv run pytest tests/test_config/test_format_js_json_attributes.py
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from djlint.reformat import formatter
from djlint.settings import Config
from tests.conftest import config_builder, printer

if TYPE_CHECKING:
    from pathlib import Path
    from typing import Any

test_data = [
    pytest.param(
        ('<div data-config=\'{"name": "значение \\\\u1234", "enabled": true}\'></div>'),
        (
            "<div data-config='{\n"
            '                    "name": "значение \\\\u1234",\n'
            '                    "enabled": true\n'
            "                  }'></div>\n"
        ),
        ({
            "format_attribute_js_json": True,
            "format_attribute_js_json_pattern": r"^data-[a-z-]+$",
            "max_attribute_length": 0,
            "indent_js": 2,
        }),
        id="json_text_that_is_not_ascii_is_not_escaped",
    ),
    pytest.param(
        ('<div data-config=\'{"name": "value"}\'></div>'),
        ('<div data-config=\'{"name": "value"}\'></div>\n'),
        ({"format_attribute_js_json": True, "max_attribute_length": 0}),
        id="json_single_property_no_formatting",
    ),
    pytest.param(
        ('<div data-config=\'{"name": "value", "enabled": true}\'></div>'),
        ('<div data-config=\'{"name": "value", "enabled": true}\'></div>\n'),
        ({"format_attribute_js_json": True, "max_attribute_length": 0, "indent_js": 2}),
        id="data_attribute_not_formatted_by_default",
    ),
    pytest.param(
        ('<div data-config=\'{"name": "value", "enabled": true}\'></div>'),
        (
            "<div data-config='{\n"
            '                    "name": "value",\n'
            '                    "enabled": true\n'
            "                  }'></div>\n"
        ),
        ({
            "format_attribute_js_json": True,
            "format_attribute_js_json_pattern": r"^data-[a-z-]+$",
            "max_attribute_length": 0,
            "indent_js": 2,
        }),
        id="json_two_properties_multiline_medium_attr",
    ),
    pytest.param(
        ('<div data-x=\'{"name": "value", "enabled": true}\'></div>'),
        (
            "<div data-x='{\n"
            '               "name": "value",\n'
            '               "enabled": true\n'
            "             }'></div>\n"
        ),
        ({
            "format_attribute_js_json": True,
            "format_attribute_js_json_pattern": r"^data-[a-z-]+$",
            "max_attribute_length": 0,
            "indent_js": 2,
        }),
        id="json_two_properties_multiline_short_attr",
    ),
    pytest.param(
        ('<div data-very-long-attribute-name=\'{"name": "value", "enabled": true}\'></div>'),
        (
            "<div data-very-long-attribute-name='{\n"
            '                                      "name": "value",\n'
            '                                      "enabled": true\n'
            "                                    }'></div>\n"
        ),
        ({
            "format_attribute_js_json": True,
            "format_attribute_js_json_pattern": r"^data-[a-z-]+$",
            "max_attribute_length": 0,
            "indent_js": 2,
        }),
        id="json_two_properties_multiline_long_attr",
    ),
    pytest.param(
        ("<div onclick='{action: \"click\"}'></div>"),
        ("<div onclick='{action: \"click\"}'></div>\n"),
        ({"format_attribute_js_json": True, "max_attribute_length": 0}),
        id="js_single_property_no_formatting",
    ),
    pytest.param(
        ("<div onclick='{action: \"click\", preventDefault: true}'></div>"),
        (
            "<div onclick='{\n"
            '                action: "click",\n'
            "                preventDefault: true\n"
            "              }'></div>\n"
        ),
        ({"format_attribute_js_json": True, "max_attribute_length": 0, "indent_js": 2}),
        id="js_two_properties_multiline",
    ),
    pytest.param(
        (
            '<div x-data="{\n'
            "  open: false,\n"
            "  toggle() {\n"
            "    this.open = !this.open\n"
            "  }\n"
            '}"></div>'
        ),
        (
            '<div x-data="{\n'
            "               open: false,\n"
            "               toggle() {\n"
            "                 this.open = !this.open\n"
            "               }\n"
            '             }"></div>\n'
        ),
        ({"format_attribute_js_json": True, "max_attribute_length": 0, "indent_js": 2}),
        id="alpine_x_data_method_multiline",
    ),
    pytest.param(
        ("<div x-data='{value: foo()}'></div>"),
        ("<div x-data='{value: foo()}'></div>\n"),
        ({"format_attribute_js_json": True, "max_attribute_length": 0, "indent_js": 2}),
        id="js_function_call_not_counted_as_property",
    ),
    pytest.param(
        ("<div onclick='foo();'></div>"),
        ("<div onclick='foo();'></div>\n"),
        ({"format_attribute_js_json": True, "max_attribute_length": 0, "indent_js": 2}),
        id="js_code_single_function_no_formatting",
    ),
    pytest.param(
        ("<div onclick='foo(); var x = 1; baz();'></div>"),
        ("<div onclick='foo();\n              var x = 1;\n              baz();'></div>\n"),
        ({"format_attribute_js_json": True, "max_attribute_length": 0, "indent_js": 2}),
        id="js_code_multiple_statements_multiline",
    ),
    pytest.param(
        ("<div onclick='foo(); baz();'></div>"),
        ("<div onclick='foo(); baz();'></div>\n"),
        ({"format_attribute_js_json": True, "max_attribute_length": 50, "indent_js": 2}),
        id="js_code_under_max_length_no_formatting",
    ),
    pytest.param(
        (
            "<div class='foo-baz'></div>"
            "<div id='my-element-id'></div>"
            "<input name='user-name' />"
            "<div title='Page Title'></div>"
            "<input type='text' />"
            "<input value='some-value' />"
            "<div role='button'></div>"
            "<div aria-label='Close Button'></div>"
            "<a href='/path/to/page'></a>"
            "<img src='/path/to/image.jpg' />"
            "<img alt='Image Description' />"
        ),
        (
            '<div class="foo-baz"></div>\n'
            '<div id="my-element-id"></div>\n'
            "<input name='user-name' />\n"
            '<div title="Page Title"></div>\n'
            "<input type='text' /><input value='some-value' />\n"
            "<div role='button'></div>\n"
            "<div aria-label='Close Button'></div>\n"
            "<a href='/path/to/page'></a>\n"
            '<img src="/path/to/image.jpg" /><img alt="Image Description" />\n'
        ),
        ({"format_attribute_js_json": True, "max_attribute_length": 0, "indent_js": 2}),
        id="non_js_attributes_no_formatting",
    ),
    pytest.param(
        ("<div onclick='{foo: \"bar\", get baz() { return this.foo; }}'></div>"),
        (
            "<div onclick='{\n"
            '                 foo: "bar",\n'
            "                 get baz() {\n"
            "                    return this.foo;\n"
            "                 }\n"
            "              }'></div>\n"
        ),
        ({"format_attribute_js_json": True, "max_attribute_length": 0, "indent_js": 3}),
        id="js_getter_function_nested_indent",
    ),
    pytest.param(
        ('<div onclick=\'{"foo": "bar", "baz": "qux"}\'></div>'),
        (
            "<div onclick='{\n"
            '                  "foo": "bar",\n'
            '                  "baz": "qux"\n'
            "              }'></div>\n"
        ),
        ({"format_attribute_js_json": True, "max_attribute_length": 0}),
        id="default indent_js behavior (no indent_js specified). Note: no indent_js specified, should use default",
    ),
    pytest.param(
        (
            '<div (click)="{ alpha: 1, beta: 2, gamma: 3 }" '
            'class="aaa bbb ccc ddd eee fff ggg">x</div>'
        ),
        (
            '<div (click)="{\n'
            "                  alpha: 1,\n"
            "                  beta: 2,\n"
            "                  gamma: 3\n"
            '              }"\n'
            '     class="aaa bbb ccc ddd eee fff ggg">x</div>\n'
        ),
        ({"format_attribute_js_json": True}),
        id='angular bindings are in the default js/json pattern; they only reach it once "(" and ")" are accepted in an attribute name',
    ),
]


@pytest.mark.parametrize(("source", "expected", "args"), test_data)
def test_base(source: str, expected: str, args: dict[str, Any]) -> None:
    output = formatter(config_builder(args), source)
    printer(expected, source, output)
    assert expected == output


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        pytest.param(
            '<button onclick="alert(&quot;Saved changes&quot;)">Save</button>',
            '<button onclick="alert(&quot;Saved changes&quot;)">Save</button>\n',
            id="quoted_js_string",
        ),
        pytest.param(
            '<div onclick="f(&quot;x&quot;)\n   g()"></div>',
            '<div onclick="f(&quot;x&quot;)\n   g()"></div>\n',
            id="multiline_js_with_references",
        ),
        pytest.param(
            '<button onclick="a &lt; b &amp;&amp; c === &#39;x&#39;">Save</button>',
            '<button onclick="a &lt; b &amp;&amp; c === &#39;x&#39;">Save</button>\n',
            id="js_operators_and_decimal_quotes",
        ),
        pytest.param(
            '<div onclick="a&& b===&#x27;x&#x27;"></div>',
            '<div onclick="a&& b===&#x27;x&#x27;"></div>\n',
            id="hexadecimal_quotes",
        ),
        pytest.param(
            '<div onclick="a&&not"></div>', '<div onclick="a&&not"></div>\n', id="legacy_reference"
        ),
        pytest.param(
            '<div x-data="{message:&quot;Your changes have been saved&quot;,open:true,count:1}"></div>',
            '<div x-data="{message:&quot;Your changes have been saved&quot;,open:true,count:1}"></div>\n',
            id="js_object",
        ),
        pytest.param(
            '<div x-data=\'{"label":"Save &amp; close","open":true}\'></div>',
            '<div x-data=\'{"label":"Save &amp; close","open":true}\'></div>\n',
            id="json_object",
        ),
        pytest.param(
            """<div x-data="{\n  url: '/x?a=1&amp;b=2',\n  open: true\n}"></div>""",
            """<div x-data="{\n  url: '/x?a=1&amp;b=2',\n  open: true\n}"></div>\n""",
            id="multiline_js_object",
        ),
        pytest.param(
            """<div onclick="/* don't */ f(&quot;x&quot;, 'y')"></div>""",
            """<div onclick="/* don't */ f(&quot;x&quot;, 'y')"></div>\n""",
            id="reference_after_quote_in_comment",
        ),
        pytest.param(
            '<div onclick="a&&b||a & b||x&y"></div>',
            '<div onclick="a && b || a & b || x & y"></div>\n',
            id="plain_js_ampersands",
        ),
        pytest.param(
            '<div onclick="a&&notReady"></div>',
            '<div onclick="a && notReady"></div>\n',
            id="legacy_name_followed_by_ascii_letter",
        ),
        pytest.param(
            '<div onclick="a&&not1"></div>',
            '<div onclick="a && not1"></div>\n',
            id="legacy_name_followed_by_ascii_digit",
        ),
        pytest.param(
            '<div onclick="a&not==ready"></div>',
            '<div onclick="a & not == ready"></div>\n',
            id="legacy_name_followed_by_equals",
        ),
        pytest.param(
            '<div onclick="open&&current&&go()"></div>',
            '<div onclick="open && current && go()"></div>\n',
            id="legacy_name_prefixes",
        ),
        pytest.param(
            """<div onclick="ready&&fetch('/x?a=1&section=2')"></div>""",
            """<div onclick="ready && fetch('/x?a=1&section=2')"></div>\n""",
            id="query_string",
        ),
    ],
)
def test_character_references(source: str, expected: str) -> None:
    config = config_builder({"format_attribute_js_json": True, "max_attribute_length": 0})
    output = formatter(config, source)

    printer(expected, source, output)
    assert expected == output
    assert output == formatter(config, output)


def test_brace_style_preserve_inline(tmp_path: Path) -> None:
    """A short object stays on its line under `preserve-inline`."""
    (tmp_path / ".djlintrc").write_text(
        '{"js": {"brace_style": "collapse,preserve-inline"}}', encoding="utf-8"
    )
    template = tmp_path / "a.html"
    template.write_text("<div></div>", encoding="utf-8")
    source = "<div onclick='foo({ a: 1 }); bar();'></div>"
    expected = "<div onclick='foo({ a: 1 });\n              bar();'></div>\n"
    config = Config(str(template), format_attribute_js_json=True, max_attribute_length=0)

    output = formatter(config, source)

    printer(expected, source, output)
    assert expected == output
