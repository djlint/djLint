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
            '<div onclick="f(&quot;x&quot;)\n              g()"></div>\n',
            id="multiline_js_with_references",
        ),
        pytest.param(
            '<button onclick="a &lt; b &amp;&amp; c === &#39;x&#39;">Save</button>',
            '<button onclick="a &lt; b &amp;&amp; c === &#39;x&#39;">Save</button>\n',
            id="js_operators_and_decimal_quotes",
        ),
        pytest.param(
            '<div onclick="a&& b===&#x27;x&#x27;"></div>',
            '<div onclick="a && b === &#x27;x&#x27;"></div>\n',
            id="hexadecimal_quotes",
        ),
        pytest.param(
            '<div onclick="a&&not"></div>',
            '<div onclick="a & &not"></div>\n',
            id="legacy_reference",
        ),
        pytest.param(
            '<div x-data="{message:&quot;Your changes have been saved&quot;,open:true,count:1}"></div>',
            '<div x-data="{\n                 message: &quot;Your changes have been saved&quot;,\n                 open: true,\n                 count: 1\n             }"></div>\n',
            id="js_object",
        ),
        pytest.param(
            '<div x-data=\'{"label":"Save &amp; close","open":true}\'></div>',
            '<div x-data=\'{\n                 "label": "Save &amp; close",\n                 "open": true\n             }\'></div>\n',
            id="json_object",
        ),
        pytest.param(
            "<div x-data=\"{\n  url: '/x?a=1&amp;b=2',\n  open: true\n}\"></div>",
            "<div x-data=\"{\n                 url: '/x?a=1&amp;b=2',\n                 open: true\n             }\"></div>\n",
            id="multiline_js_object",
        ),
        pytest.param(
            "<div onclick=\"/* don't */ f(&quot;x&quot;, 'y')\"></div>",
            "<div onclick=\"/* don't */\n              f(&quot;x&quot;, 'y')\"></div>\n",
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
            "<div onclick=\"ready&&fetch('/x?a=1&section=2')\"></div>",
            "<div onclick=\"ready && fetch('/x?a=1&section=2')\"></div>\n",
            id="query_string",
        ),
        pytest.param(
            '<div onclick="f(1,2)&#10;g()"></div>',
            '<div onclick="f(1,2)&#10;g()"></div>\n',
            id="whitespace_reference",
        ),
        pytest.param(
            '<div onclick="f(&#39a&#39,1)"></div>',
            '<div onclick="f(&#39a&#39, 1)"></div>\n',
            id="reference_without_semicolon",
        ),
        pytest.param(
            "<div x-data=\"{label:'a&nbsp;b',open:true}\"></div>",
            "<div x-data=\"{\n                 label: 'a&nbsp;b',\n                 open: true\n             }\"></div>\n",
            id="reference_to_a_non_breaking_space",
        ),
        pytest.param(
            '<div x-data="{&quot;a&quot;:1,&quot;b&quot;:&quot;x &amp;amp; y&quot;}"></div>',
            '<div x-data="{\n                 &quot;a&quot;: 1,\n                 &quot;b&quot;: &quot;x &amp;amp; y&quot;\n             }"></div>\n',
            id="json_with_quote_references",
        ),
    ],
)
def test_character_references(source: str, expected: str) -> None:
    """The code is laid out as the browser reads it, with its references kept."""
    config = config_builder({"format_attribute_js_json": True, "max_attribute_length": 0})
    output = formatter(config, source)

    printer(expected, source, output)
    assert expected == output
    assert output == formatter(config, output)


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        pytest.param(
            '<div onclick="f()\n  g()"></div>',
            '<div onclick="f()\n              g()"></div>\n',
            id="statements_without_semicolons",
        ),
        pytest.param(
            '<div x-data="{\n  a: 1, // it\'s first\n  b: 2\n}"></div>',
            '<div x-data="{\n                 a: 1, // it\'s first\n                 b: 2\n             }"></div>\n',
            id="line_comment",
        ),
        pytest.param(
            '<div x-data="{\n  a: `x\n  y`,\n  b: 2\n}"></div>',
            '<div x-data="{\n                 a: `x\n  y`,\n                 b: 2\n             }"></div>\n',
            id="template_literal",
        ),
        pytest.param(
            '<div onclick="/* a\n * b\n */\nf()"></div>',
            '<div onclick="/* a\n               * b\n               */\n              f()"></div>\n',
            id="starred_block_comment",
        ),
        pytest.param(
            '<div onclick="/* a\n  b */ f(1,2)"></div>',
            '<div onclick="/* a\n  b */ f(1,2)"></div>\n',
            id="loose_block_comment",
        ),
        pytest.param(
            '<div x-data="{\n  open: false\n}"></div>',
            '<div x-data="{\n                 open: false\n             }"></div>\n',
            id="object_with_one_property",
        ),
        pytest.param(
            '<div x-data=\'{\n  "a": [{"b": 1}, 2],\n  "c": 3}\'></div>',
            '<div x-data=\'{\n                 "a": [\n                     {\n                         "b": 1\n                     },\n                     2\n                 ],\n                 "c": 3\n             }\'></div>\n',
            id="json_with_a_list",
        ),
        pytest.param(
            """<div x-data='{"a":1e3,"a":2,"b":3}'></div>""",
            """<div x-data='{
                 "a": 1e3,
                 "a": 2,
                 "b": 3
             }'></div>
""",
            id="json_values_as_written",
        ),
        pytest.param(
            '<div onclick="\n  f(\n1)\n" id="a"></div>',
            '<div onclick="f(\n                  1)"\n     id="a"></div>\n',
            id="breaks_the_layout_drops",
        ),
    ],
)
def test_line_breaks(source: str, expected: str) -> None:
    """A line break may end a statement or a comment, or be part of a string."""
    config = config_builder({"format_attribute_js_json": True, "max_attribute_length": 0})
    output = formatter(config, source)

    printer(expected, source, output)
    assert expected == output
    assert output == formatter(config, output)


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        pytest.param(
            '<div x-data="{a:{{ b }},c:\'{% url "x" %}\'}"></div>',
            '<div x-data="{\n                 a: {{ b }},\n                 c: \'{% url "x" %}\'\n             }"></div>\n',
            id="variable",
        ),
        pytest.param(
            '<div onclick="{% if a %}f(1);{% else %}g(1);{% endif %}h()"></div>',
            '<div onclick="{% if a %}f(1);\n              {% else %}g(1);\n              {% endif %}h()"></div>\n',
            id="condition",
        ),
        pytest.param(
            '<div x-data="{ {% if a %}\nx: 1,{% endif %}\n y: 2 }"></div>',
            '<div x-data="{\n                 {% if a %}\n                 x: 1,\n                 {% endif %}\n                 y: 2\n             }"></div>\n',
            id="condition_over_lines",
        ),
        pytest.param(
            '<div x-data="{a:1,{# note #}b:2}"></div>',
            '<div x-data="{\n                 a: 1,\n                 {# note #}b: 2\n             }"></div>\n',
            id="comment",
        ),
        pytest.param(
            "<div x-data=\"{a:{{ b|default:'&quot;' }},c:&quot;d&quot;}\"></div>",
            "<div x-data=\"{\n                 a: {{ b|default:'&quot;' }},\n                 c: &quot;d&quot;\n             }\"></div>\n",
            id="reference_in_a_tag",
        ),
        pytest.param(
            """<div onclick="f({% if a %}'b'{% endif %},1)"></div>""",
            """<div onclick="f({% if a %}'b'{% endif %},1)"></div>\n""",
            id="string_in_a_condition",
        ),
        pytest.param(
            '<div onclick="x = {{ a }};f(x)"></div>',
            '<div onclick="x = {{ a }};\n              f(x)"></div>\n',
            id="assigned_variable",
        ),
        pytest.param(
            '<div onclick="x{{ operator }}=1;f(x)"></div>',
            '<div onclick="x{{ operator }}=1;f(x)"></div>\n',
            id="part_of_an_operator",
        ),
        pytest.param(
            """<div onclick="f('/*{{ a }}*/',1)"></div>""",
            """<div onclick="f('/*{{ a }}*/', 1)"></div>\n""",
            id="between_comment_delimiters",
        ),
        pytest.param(
            '<div onclick="f(1{{ b }},2)"></div>',
            '<div onclick="f(1{{ b }},2)"></div>\n',
            id="tag_ending_a_number",
        ),
        pytest.param(
            '<div onclick="f({{{ a }}},1);g()"></div>',
            '<div onclick="f({{{ a }}}, 1);\n              g()"></div>\n',
            id="triple_braces",
        ),
    ],
)
def test_template_tags(source: str, expected: str) -> None:
    """A template tag is no code, so it is kept whole."""
    config = config_builder({"format_attribute_js_json": True, "max_attribute_length": 0})
    output = formatter(config, source)

    printer(expected, source, output)
    assert expected == output
    assert output == formatter(config, output)


def test_reference_that_would_run_on() -> None:
    """Without the space after it, `&#x28 a` would be read as `&#x28a`."""
    config = config_builder({"format_attribute_js_json": True, "max_attribute_length": 0})
    source = '<div onclick="f&#x28 a)"></div>\n'

    assert formatter(config, source) == source


def test_reference_with_too_many_digits() -> None:
    config = config_builder({
        "format_attribute_js_json": True,
        "max_attribute_length": 0,
        "max_line_length": 6000,
    })
    source = f'<div onclick="f(&#{"0" * 5000}39;a&#39;,1)"></div>\n'

    assert formatter(config, source) == source


def test_wrapped_line_beside_a_template_literal(tmp_path: Path) -> None:
    """Wrapping does not make the lines of a literal the beautifier's to indent."""
    (tmp_path / ".djlintrc").write_text('{"js": {"wrap_line_length": 30}}', encoding="utf-8")
    template = tmp_path / "a.html"
    template.write_text("<div></div>", encoding="utf-8")
    config = Config(str(template), format_attribute_js_json=True, max_attribute_length=0)
    source = "<div onclick='f(123456789, 123456789, 123456789);x = `a\nb`'></div>"
    expected = (
        "<div onclick='f(123456789, 123456789,\n"
        "                  123456789);\n"
        "              x = `a\nb`'></div>\n"
    )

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
