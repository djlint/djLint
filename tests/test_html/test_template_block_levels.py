"""Test the level of the lines in and after template blocks.

uv run pytest tests/test_html/test_template_block_levels.py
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
        """\
{{#if a }}
    <p>b</p>
{{else if c}}
    <p>d</p>
{{else}}
    <p>e</p>
{{/if}}
""",
        {"profile": "handlebars"},
        id="a chained else",
    ),
    pytest.param(
        """\
<div>
    {{#unless a}}
        {{#tr}}
            b
            {{#*inline "c"}}<b>d</b>{{/inline}}
        {{/tr}}
        {{^items}}
            <p>e</p>
        {{/items}}
        {{#> layout}}
            <p>f</p>
        {{/layout}}
    {{/unless}}
    <p>g</p>
</div>
""",
        {"profile": "handlebars"},
        id="handlebars blocks of any name",
    ),
    pytest.param(
        """\
<div>
    {{~#if a~}}
        <p>b</p>
    {{~else~}}
        <p>c</p>
    {{~/if~}}
</div>
""",
        {"profile": "handlebars"},
        id="handlebars whitespace control",
    ),
    pytest.param(
        """\
<div>
    {{#if a }}
        {{#tr}}
        b
        {{/tr}}
        <p>c</p>
    {{/if}}
</div>
""",
        {"profile": "handlebars", "ignore_blocks": "tr"},
        id="an ignored handlebars block",
    ),
    pytest.param(
        """\
<div>
    {% if a %}
        {% element p %}
        <b>b</b>
        {% endelement %}
        <p>c</p>
    {% endif %}
    <p>d</p>
</div>
""",
        {"profile": "django"},
        id="an end tag of an unknown block",
    ),
    pytest.param(
        """\
<div>
    {% if a %}
        {% element p %}
            <b>b</b>
        {% endelement %}
        <p>c</p>
    {% endif %}
</div>
""",
        {"profile": "django", "custom_blocks": "element"},
        id="a custom block",
    ),
    pytest.param(
        """\
<div>
    {% asyncAll a in b %}
        <p>c</p>
    {% endall %}
</div>
""",
        {"profile": "nunjucks"},
        id="a block whose end has another name",
    ),
    pytest.param(
        """\
<div>
    {% for a in b %}
        c {% if d %}
        e {% endif %}
        <p>f</p>
    {% endfor %}
</div>
""",
        {"profile": "jinja"},
        id="a block opened after text",
    ),
    pytest.param(
        """\
<div>
    <div>
        {% if a %} <a href="b">c</a>
            <p>d</p>
        {% endif %}
    </div>
</div>
""",
        {"profile": "jinja"},
        id="a tag with attributes after a block opens",
    ),
    pytest.param(
        """\
<div>
    {% if a %}
        {% trans count=b %}
        c
        {% pluralize %}
        d
        {% endtrans %}
    {% endif %}
</div>
""",
        {"profile": "jinja"},
        id="a branch of a block that is not indented",
    ),
    pytest.param(
        """\
<div>
    {% trans count=b %}
        c
    {% pluralize %}
        d
    {% endtrans %}
</div>
""",
        {"profile": "jinja", "custom_blocks": "trans"},
        id="a branch of a custom trans block",
    ),
    pytest.param(
        """\
<div>
    {% if a %}
        b
    {% elseif c %}
        d
    {% endif %}
</div>
""",
        {"profile": "html"},
        id="an elseif",
    ),
    pytest.param(
        """\
<div>
    text {{#tr
        value}}
    <p>a</p>
    {{/tr}}
    <p>b</p>
</div>
""",
        {"profile": "handlebars"},
        id="a tag across lines after text",
    ),
    pytest.param(
        """\
<div>
    <pre>a
b</pre> {{#tr}}
    <p>c</p>
    {{/tr}}
    <p>d</p>
</div>
""",
        {"profile": "handlebars"},
        id="a block after the end of a pre",
    ),
    pytest.param(
        """\
<div>
    <!--
-->{{#tr}}
        <p>c</p>
    {{/tr}}
    <p>d</p>
</div>
""",
        {"profile": "handlebars"},
        id="a block right after a comment",
    ),
    pytest.param(
        """\
<h3>
    {% if a %}
        b
    {% else %}#{% endif %}
</h3>
""",
        {"profile": "django"},
        id="an else on the line of its end tag",
    ),
    pytest.param(
        """\
{% for a in b %}
    <h3>
        {% if c %}
            {% if d %}
                e
            {% else %}#{% endif %}{% endif %}
    </h3>
{% endfor %}
<p>f</p>
""",
        {"profile": "django"},
        id="an else on the line of the end tags of two blocks",
    ),
    pytest.param(
        """\
{{#with (lookup a "}}") b="{{/with}}"}}
    c
{{/with}}
""",
        {"profile": "handlebars"},
        id="tags in strings",
    ),
    pytest.param(
        """\
<div>
    {{#tr
        value}}{{/tr}}
    <p>a</p>
</div>
""",
        {"profile": "handlebars"},
        id="a tag across lines closed on its last one",
    ),
    pytest.param(
        """\
{{#if a }}
    {{# tr}}
    {{#> layout}}
    b
    {{/layout}}
    {{/ tr}}
    <p>c</p>
{{/if}}
""",
        {"profile": "handlebars", "ignore_blocks": "tr,layout"},
        id="ignored blocks",
    ),
]


@pytest.mark.parametrize(("expected", "args"), test_data)
def test_level(expected: str, args: dict[str, Any]) -> None:
    source = "".join(line.lstrip() for line in expected.splitlines(keepends=True))
    config = config_builder(args)
    output = formatter(config, source)

    printer(expected, source, output)
    assert expected == output
    assert formatter(config, output) == output


@pytest.mark.parametrize(
    ("comment", "profile"),
    [
        ("{{!-- it's --}}", "handlebars"),
        ("{{! it's }}", "handlebars"),
        ("{{/* it's */}}", "golang"),
    ],
)
def test_quotes_in_comments(comment: str, profile: str) -> None:
    source = f"{comment}\n<div><div>x</div></div>\n{comment}\n"
    expected = f"{comment}\n<div>\n    <div>x</div>\n</div>\n{comment}\n"
    output = formatter(config_builder({"profile": profile}), source)

    printer(expected, source, output)
    assert expected == output


def test_end_tags_without_spaces() -> None:
    source = '{%for i in images%}{%if i%}<img src="a">{%endif%}{%endfor%}\n'
    expected = """\
{% for i in images %}
    {% if i %}<img src="a">{% endif %}
{% endfor %}
"""
    config = config_builder({"profile": "jinja"})
    output = formatter(config, source)

    printer(expected, source, output)
    assert expected == output
    assert formatter(config, output) == output
