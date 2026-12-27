"""Test where the blocks djLint leaves alone end.

uv run pytest tests/test_html/test_ignored_block_ends.py
"""

from __future__ import annotations

import pytest

from djlint.reformat import formatter
from tests.conftest import config_builder, printer

test_data = [
    pytest.param("{# one\n two #}{# c #}", "all", id="a whole comment after the end"),
    pytest.param("<!-- one\n two --> <pre>x</pre>", "all", id="a whole pre after the end"),
    pytest.param("<pre>\n <!-- a --> b\n<!-- c\nd --></pre>", "all", id="a comment before the end"),
    pytest.param(
        "<pre>\n a #} b\n   c -->\n  d ?>\n  e %}\n</pre>", "all", id="other ends in a pre"
    ),
    pytest.param(
        "<pre>\n    </script>\n    {% endcomment %}\n  a\n</pre>",
        "all",
        id="closing tags in a pre keep their whitespace",
    ),
    pytest.param(
        "<!--\n a #} b\n   c {% endfilter %}\n    </script>\n  d </pre>\n-->",
        "all",
        id="other ends in a comment",
    ),
    pytest.param(
        "<!--\n<script>\n  a\n    </script>\n    <p>b</p>\n-->", "all", id="a script in a comment"
    ),
    pytest.param(
        "{% filter a %}\n{% filter b %}\n  a\n{% endfilter %}\nc\n{% endfilter %}",
        "jinja",
        id="a filter in a filter",
    ),
    pytest.param(
        "{% filter a %}\n<pre>\n  a\n</pre>\n   c\n{% endfilter %}", "jinja", id="a pre in a filter"
    ),
    pytest.param(
        "{% filter a %}\n{% blocktrans trimmed %}\n  a\n{% endblocktrans %}\n   c\n{% endfilter %}",
        "all",
        id="a trimmed blocktrans in a filter",
    ),
    pytest.param(
        "{# djlint:off #}\n<p>\n  a</p>\n{# c\nd #}\n   <b>x\n</b>\n    {# djlint:on #}",
        "jinja",
        id="a comment where djLint is off",
    ),
    pytest.param(
        "{{/* a\n      b\n   <p>c\n */}}", "golang", id="a go comment keeps its indentation"
    ),
    pytest.param(
        "{{- /*\n  @example {{ partial `a` }}\n*/ -}}", "golang", id="a trimming go comment"
    ),
    pytest.param("{{!-- a\n      b }}\n   <p>c\n --}}", "handlebars", id="a handlebars comment"),
    pytest.param("{{~!-- a\n   <p>c\n --~}}", "handlebars", id="a trimming handlebars comment"),
    pytest.param("{{! a\n      b\n   <p>c }}", "handlebars", id="a short handlebars comment"),
    pytest.param(
        "{%- comment -%}\n      a\n   <p>b\n    {%- endcomment -%}",
        "liquid",
        id="a trimming comment",
    ),
    pytest.param(
        "{% filter a %}{% filter b %}x{% endfilter %}\n   c   \n  {% endfilter %}",
        "jinja",
        id="text after a nested filter",
    ),
    pytest.param(
        "{% filter a %}\n   {# {% filter b %} #} c\n  {% endfilter %}",
        "jinja",
        id="a commented out filter in a filter",
    ),
    pytest.param(
        "{% filter a %}\n   {# {% endfilter %} #} <p>c\n  {% endfilter %}",
        "jinja",
        id="a commented out end of a filter",
    ),
    pytest.param(
        "{% filter a %}\n   {# b\n {% endfilter %}\n {% filter c %} #} <p>c\n  {% endfilter %}",
        "jinja",
        id="filter tags in a comment over several lines",
    ),
    pytest.param(
        "{% filter a %}\n {# {% endfilter %} {# b #}\n   c   \n  {% endfilter %}",
        "jinja",
        id="a comment opener in a comment",
    ),
    pytest.param(
        '{% filter a %}\n   b  \n{{ "{% filter c %}" }}\n   d  \n  {% endfilter %}',
        "jinja",
        id="a filter tag in a string",
    ),
    pytest.param(
        "{% filter a %}\n   b  \n" + "{% filter c %}" * 2 + "\n  d  \n" + "{% endfilter %}" * 3,
        "jinja",
        id="filters three deep",
    ),
    pytest.param("{%- filter a -%}\n  a\n   b\n{%- endfilter -%}", "jinja", id="a trimming filter"),
    pytest.param(
        "{% blocktrans %}\n<div>\n a</div><p>b</p>\n c{% endblocktrans %}",
        "django",
        id="text before the end of a blocktrans",
    ),
    pytest.param(
        "{% filter a %}\n<div>\n a</div><p>b</p>\n c{% endfilter %}",
        "jinja",
        id="text before the end of a filter",
    ),
    pytest.param(
        "<pre>\n<div>\n a</div><p>b</p>\n c{% if d %}e{% endif %}</pre>",
        "jinja",
        id="a template block before the end of a pre",
    ),
    pytest.param(
        "<!--\n<div>\n a</div><p>b</p>\n c{% if d %}e{% endif %} -->",
        "jinja",
        id="a template block before the end of a comment",
    ),
    pytest.param(
        "text {% if d %}e{% endif %} <!--\n<div>\n a</div><p>b</p>\n-->",
        "jinja",
        id="a template block before a comment",
    ),
    pytest.param(
        "{% blocktrans %}a<br/>b <A  href='c' >d</A>{% endblocktrans %}",
        "django",
        id="tags in a blocktrans",
    ),
    pytest.param(
        "{% filter force_escape %}\n<br/><img src='a'>\n<b\n  id=c>d</b>\n{% endfilter %}",
        "django",
        id="tags in a filter",
    ),
]


@pytest.mark.parametrize(("block", "profile"), test_data)
def test_block_is_left_alone(block: str, profile: str) -> None:
    source = f"<div>\n{block}\n<div>\n<p>x</p>\n</div>\n</div>\n"
    expected = f"<div>\n    {block}\n    <div>\n        <p>x</p>\n    </div>\n</div>\n"
    config = config_builder({"profile": profile})
    output = formatter(config, source)

    printer(expected, source, output)
    assert expected == output
    assert formatter(config, output) == output
