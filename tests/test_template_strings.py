"""Test that the strings in template tags are not read as markup.

uv run pytest tests/test_template_strings.py
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from djlint.formatter.template_strings import hold_string_braces
from djlint.lint import linter
from djlint.reformat import formatter
from djlint.settings import Config
from tests.conftest import config_builder, lint_printer, printer

if TYPE_CHECKING:
    from pathlib import Path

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


@pytest.mark.parametrize("profile", ["all", "django", "handlebars", "jinja"])
@pytest.mark.parametrize(
    "source",
    [
        pytest.param('<a href="{{ "{{" }} url {{ "}}" }}">b</a>\n', id="H025"),
        pytest.param(
            '<img src="a" height="1" width="1" title="{% trans "Next >" %}" alt="b">\n', id="H013"
        ),
        pytest.param('<a title="{{ f("a = b") }}">c</a>\n', id="H012"),
        pytest.param('<a title="{{ f("a  b") }}">c</a>\n', id="T032"),
        pytest.param('{% if a == "{%%}" %}<p>b</p>{% endif %}\n', id="T038"),
        pytest.param('<a title="{% trans "it\'s >" %}" href=\'#b\'>c</a>\n', id="apostrophe"),
        pytest.param("<a title='{{ f(\"it's\") }}'>b</a>\n", id="H008"),
        pytest.param("<a title='\"b\" {{ f('a') }}'>c</a>\n", id="H008_quote_in_the_text"),
    ],
)
def test_no_rule_reads_a_string(source: str, profile: str) -> None:
    output = linter(config_builder({"profile": profile}), source, "-", "-")

    lint_printer(source, [], output["-"])
    assert not output["-"]


@pytest.mark.parametrize("string", ["{a}", "\u29fca"])
def test_a_finding_shows_the_template_as_written(string: str) -> None:
    source = f'<img src="{{{{ f("{string}") }}}}">\n'
    output = linter(config_builder({"profile": "jinja", "include": "H006"}), source, "-", "-")

    assert {error["match"] for error in output["-"]} == {source.strip()[:20]}


def test_a_symbol_in_the_text_is_no_quote() -> None:
    config = config_builder({"profile": "jinja"})
    output = linter(config, "<a title='\u29fc\u29fe {{ x }}'>b</a>\n", "-", "-")

    assert [error["code"] for error in output["-"]] == ["H008"]


def test_a_rule_of_the_project_sees_the_strings(tmp_path: Path) -> None:
    rules = tmp_path / ".djlint_rules.yaml"
    rules.write_text(
        "- rule:\n    name: X001\n    message: No.\n    patterns:\n      - '{{ f\\(\"{a}\"\\) }}'\n",
        encoding="utf-8",
    )
    config = Config("-", profile="jinja", rules=rules)
    output = linter(config, '<a title="{{ f("{a}") }}">b</a>\n', "-", "-")

    assert [(error["code"], error["match"]) for error in output["-"]] == [
        ("X001", '{{ f("{a}") }}')
    ]
