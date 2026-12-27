"""Test that the formatter keeps the strings in template tags as written.

uv run pytest tests/test_template_strings.py
"""

from __future__ import annotations

import pytest

from djlint.formatter.template_strings import hold_string_braces
from djlint.reformat import formatter
from tests.conftest import config_builder, printer

# Formatted as it stands under every profile.
kept = [
    pytest.param('<p>{{ f("}}") }}</p>', id="closing_braces_in_a_call"),
    pytest.param('<p>{{ f(x, "{{b", "c}} )") }}</p>', id="braces_in_several_arguments"),
    pytest.param('<p>{{ x ~ "a}}b" ~ y }}</p>', id="closing_braces_in_an_expression"),
    pytest.param('<p>{{ "{%b%}" }} {{ "{#" }}</p>\n<p>c</p>', id="other_delimiters"),
    pytest.param('{% if a == "%}" and b == "{{c}}" %}<p>d</p>{% endif %}', id="condition"),
    pytest.param('{% set x = "{{a}}" ~ b %}', id="set"),
    pytest.param('<a title="{{ f(\'}}\') }}" class="b">c</a>', id="attribute"),
    pytest.param('<p>{{ f({"a": {"b": c}}, "}}") }}</p>', id="nested_dict"),
    pytest.param('<p>{{ x|f({"a": {"b": c}}) }}</p>', id="nested_dict_in_a_filter"),
    pytest.param("<p>it's {{ a }} and don't {{ b }}</p>", id="apostrophes_in_text"),
    pytest.param("{# it's #}\n<p>{{ f(\"{{a\", 'b') }}</p>", id="apostrophe_in_a_comment"),
    pytest.param("{% raw %}{{ ' }}{% endraw %}\n<p>{{ f(\"{{a\", 'b') }}</p>", id="raw_block"),
    pytest.param(
        '<p>{{ f("\u29fc a", \'&#x29FC;\', "\\u29fd") }}</p>', id="the_characters_held_with"
    ),
    pytest.param('<p>{{ f("a", \'b\', "it\'s") }}</p>', id="quotes_of_each_argument"),
    pytest.param("{% set x = [(\"a\", 'b')] %}", id="quotes_in_a_literal"),
]


@pytest.mark.parametrize("profile", ["all", "html", "jinja", "nunjucks", "tera"])
@pytest.mark.parametrize("source", kept)
def test_kept(source: str, profile: str) -> None:
    source = f"{source}\n"
    output = formatter(config_builder({"profile": profile}), source)

    printer(source, source, output)
    assert source == output


# An attribute's quotes end it in Vue and Angular, wherever they are.
@pytest.mark.parametrize("profile", ["all", "angular", "django", "html", "jinja", "nunjucks"])
@pytest.mark.parametrize(
    "source",
    [
        "<a title=\"{{ f('a') }}\">b</a>\n",
        "<a title='{{ f(\"a\") }}'>b</a>\n",
        "<a title=\"{{ f(1, 'a') }}\">b</a>\n",
        "<a title='{{ f({}, \"a\") }}'>b</a>\n",
        "<a title=\"{{ f('<') }} {{ g('a') }}\">b</a>\n",
        "<a title=\"{% set x = ['a'] %}\">b</a>\n",
    ],
)
def test_attribute_quotes(source: str, profile: str) -> None:
    output = formatter(config_builder({"profile": profile}), source)

    printer(source, source, output)
    assert source == output


@pytest.mark.parametrize(
    "unit",
    ['{{ "', "{% if '", "{{ {", '{{ {"{ ', "{# ", "{% raw %}", "{{!-- ", "{{/* ", "{{{{raw}}}} "],
)
def test_unclosed_run_is_left_as_written(unit: str) -> None:
    source = unit * 2000

    assert hold_string_braces(source) == (source, False)
