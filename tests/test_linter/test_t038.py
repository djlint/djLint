"""Test unclosed template block tags.

uv run pytest tests/test_linter/test_t038.py
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from djlint.settings import Config
from tests.conftest import lint_printer, linter

if TYPE_CHECKING:
    from djlint.types import LintError

django_test_data = [
    pytest.param(
        ("{% if x %}\n<p>hello</p>\n"),
        ([
            {
                "code": "T038",
                "line": "1:0",
                "match": "{% if x %}",
                "message": "Block tag has no matching end tag.",
            }
        ]),
        id="unclosed_if",
    ),
    pytest.param(("{% if x %}\n<p>hello</p>\n{% endif %}\n"), ([]), id="closed_if"),
    pytest.param(
        ('{% with a="{%" %}x{% endwith %}\n'), ([]), id="an opener inside a string is text"
    ),
    pytest.param(
        ("<p>hello</p>\n{% endfor %}\n"),
        ([
            {
                "code": "T038",
                "line": "2:0",
                "match": "{% endfor %}",
                "message": "End tag has no matching block tag.",
            }
        ]),
        id="orphan_endfor",
    ),
    pytest.param(
        ("{% if x %}{% for y in z %}{% endif %}\n"),
        ([
            {
                "code": "T038",
                "line": "1:10",
                "match": "{% for y in z %}",
                "message": "Block tag has no matching end tag.",
            }
        ]),
        id="crossed_blocks",
    ),
    pytest.param(("{% if x %}hello{% end %}\n"), ([]), id="a bare end closes the open block"),
    pytest.param(
        ("<p>hello</p>\n{% end %}\n"),
        ([
            {
                "code": "T038",
                "line": "2:0",
                "match": "{% end %}",
                "message": "End tag has no matching block tag.",
            }
        ]),
        id="a bare end with nothing open",
    ),
    pytest.param(
        ("{% block a %}\n<p>hello</p>\n"),
        ([
            {
                "code": "T038",
                "line": "1:0",
                "match": "{% block a %}",
                "message": "Block tag has no matching end tag.",
            }
        ]),
        id="unclosed_block",
    ),
    pytest.param(
        ("{% block a %}\n<p>hello</p>\n{% endblock b %}\n"),
        ([
            {
                "code": "T038",
                "line": "3:0",
                "match": "{% endblock b %}",
                "message": "Endblock name should match opening block name.",
            }
        ]),
        id="mismatched_endblock_name",
    ),
    pytest.param(
        ("{% block a %}\n<p>hello</p>\n{% endblock a %}\n"), ([]), id="named_endblock_matches"
    ),
    pytest.param(("{% verbatim %}\n{% if x %}\n{% endverbatim %}\n"), ([]), id="inside_verbatim"),
    pytest.param(("{% if a %}\n{% if b %}\n{% endif %}\n{% endif %}\n"), ([]), id="nested_closed"),
    pytest.param(('{% url "home" %}\n{% include "a.html" %}\n'), ([]), id="single_tags"),
    pytest.param(
        ("{% if x %}{# comment #}\ntext\n{% endif %}\n"),
        ([]),
        id="comment after block tag (issue 2297)",
    ),
    pytest.param(
        ("{# comment #}{% if x %}\ntext\n{% endif %}\n"), ([]), id="comment_before_block_tag"
    ),
    pytest.param(
        ("{% if x %}{# comment #}\ntext\n"),
        ([
            {
                "code": "T038",
                "line": "1:0",
                "match": "{% if x %}",
                "message": "Block tag has no matching end tag.",
            }
        ]),
        id="unclosed_if_with_comment_after",
    ),
    pytest.param(("{# {% if x %} #}\n"), ([]), id="block_tag_inside_comment"),
    pytest.param(
        ('{% if "<!-- x -->" %}\n<p>hello</p>\n{% endif %}\n'),
        ([]),
        id="block_tag_wrapping_ignored_block",
    ),
]


@pytest.mark.parametrize(("source", "expected"), django_test_data)
def test_django(source: str, expected: list[LintError], django_config: Config) -> None:
    filename = "test.html"
    output = linter(django_config, source, filename, filename)

    lint_printer(source, expected, output[filename])

    mismatch = (
        *(x for x in output[filename] if x not in expected),
        *(x for x in expected if x not in output[filename]),
    )
    assert not mismatch


jinja_test_data = [
    pytest.param(("{% set x = 1 %}\n"), ([]), id="set_assignment_is_not_a_block"),
    pytest.param(("{% raw %}\n{% if x %}\n{% endraw %}\n"), ([]), id="inside_raw"),
    pytest.param(("{% set x %}\ncontent\n{% endset %}\n"), ([]), id="set_block_closed"),
    pytest.param(
        ('{% macro input(name) %}\n<input name="{{ name }}">\n'),
        ([
            {
                "code": "T038",
                "line": "1:0",
                "match": "{% macro input(name)",
                "message": "Block tag has no matching end tag.",
            }
        ]),
        id="unclosed_macro",
    ),
    pytest.param(
        ("{% if my_variable %}{# Comment is here #}\ntext\n{% endif %}\n"),
        ([]),
        id="issue 2297 comment after block tag (issue 2297)",
    ),
    pytest.param(
        ("{%+ for item in seq +%}\n{{ item }}\n{%+ endfor +%}\n"),
        ([]),
        id="issue 2396 whitespace control plus (issue 2396)",
    ),
    pytest.param(
        ("{%+ if x +%}\ntext\n"),
        ([
            {
                "code": "T038",
                "line": "1:0",
                "match": "{%+ if x +%}",
                "message": "Block tag has no matching end tag.",
            }
        ]),
        id="issue_2396_unclosed_if_with_plus",
    ),
    pytest.param(
        ("{% block a %}\ntext\n{% endblock a +%}\n"), ([]), id="issue_2396_named_endblock_with_plus"
    ),
    pytest.param(
        (
            "---\n"
            "key: value\n"
            "{% for x in [1, 2] %}\n"
            "{% if x %}\n"
            "---\n"
            "key: value\n"
            "{% endif %}\n"
            "{% endfor %}\n"
        ),
        ([]),
        id="issue 2429 yaml document separator (issue 2429)",
    ),
    pytest.param(
        ('{% if show %}\n    {{ "{# x" }}\n{% endif %}\n{# comment #}\n'),
        ([]),
        id="comment opener inside a string (issue 2579)",
    ),
    pytest.param(
        (
            "{% if show %}\n"
            "{% set msg = '{n, plural, one {# item} other {# items}}' %}\n"
            "{{ msg }}\n{% endif %}\n{# comment #}\n"
        ),
        ([]),
        id="icu plural inside a set tag (issue 2579)",
    ),
]


@pytest.mark.parametrize(("source", "expected"), jinja_test_data)
def test_jinja(source: str, expected: list[LintError], jinja_config: Config) -> None:
    filename = "test.html"
    output = linter(jinja_config, source, filename, filename)

    lint_printer(source, expected, output[filename])

    mismatch = (
        *(x for x in output[filename] if x not in expected),
        *(x for x in expected if x not in output[filename]),
    )
    assert not mismatch


handlebars_test_data = [
    pytest.param(
        ("{{#if asdf}}\n    {{ jkl }}\n"),
        ([
            {
                "code": "T038",
                "line": "1:0",
                "match": "{{#if asdf}}",
                "message": "Block tag has no matching end tag.",
            }
        ]),
        id="issue 202 unclosed if (issue 202)",
    ),
    pytest.param(("{{#if asdf}}\n    {{ jkl }}\n{{/if}}\n"), ([]), id="closed_if"),
    pytest.param(("{{#each items}}\n    {{ this }}\n{{/each}}\n"), ([]), id="each"),
    pytest.param(("{{^person}}\n    none\n{{/person}}\n"), ([]), id="inverted_section"),
    pytest.param(("{{#custom}}\n    {{ this }}\n{{/custom}}\n"), ([]), id="custom_section"),
    pytest.param(
        ("{{ jkl }}\n{{/if}}\n"),
        ([
            {
                "code": "T038",
                "line": "2:0",
                "match": "{{/if}}",
                "message": "End tag has no matching block tag.",
            }
        ]),
        id="orphan_close",
    ),
    pytest.param(
        ("{{~#if a}}\n    b\n"),
        ([
            {
                "code": "T038",
                "line": "1:0",
                "match": "{{~#if a}}",
                "message": "Block tag has no matching end tag.",
            }
        ]),
        id="unclosed_with_whitespace_control",
    ),
    pytest.param(("{{~#if a~}}\n    b\n{{~/if~}}\n"), ([]), id="closed_with_whitespace_control"),
    pytest.param(
        ("{{~!-- {{#if x}} --~}}\n"), ([]), id="block_tag_inside_whitespace_control_comment"
    ),
    pytest.param(
        ('{{a "{{~#if x}}"}}{{a "{{~/if}}"}}{{a "{{#if x}}"}}\n'), ([]), id="tags_in_expressions"
    ),
    pytest.param(("{{/* it's */}}{{#if x}}{{/if}}{{/* it's */}}\n"), ([]), id="golang_comment"),
    pytest.param(
        ('{{~#with (lookup a "}}") b="{{~/if}}" c="\\"}}"}}{{~/with}}\n'),
        ([]),
        id="tags_in_strings",
    ),
    pytest.param(("{{!-- {{#if x}} --}}\n"), ([]), id="block_tag_inside_comment"),
    pytest.param(("{{! {{#if x}} }}\n"), ([]), id="block_tag_inside_inline_comment"),
    pytest.param(("{{{{raw}}}}{{{{/raw}}}}\n"), ([]), id="raw_block"),
    pytest.param(("{{{{raw}}}}{{#if x}}{{{{/raw}}}}\n"), ([]), id="raw_block_with_content"),
]


@pytest.mark.parametrize(("source", "expected"), handlebars_test_data)
def test_handlebars(source: str, expected: list[LintError], handlebars_config: Config) -> None:
    filename = "test.html"
    output = linter(handlebars_config, source, filename, filename)

    lint_printer(source, expected, output[filename])

    mismatch = (
        *(x for x in output[filename] if x not in expected),
        *(x for x in expected if x not in output[filename]),
    )
    assert not mismatch


custom_blocks_test_data = [
    pytest.param(
        ("{% component 'calendar' %}\n<p>hello</p>\n"),
        ([
            {
                "code": "T038",
                "line": "1:0",
                "match": "{% component 'calend",
                "message": "Block tag has no matching end tag.",
            }
        ]),
        id="unclosed_custom_block",
    ),
    pytest.param(
        ('{% component "calendar" date="2015-06-19" / %}\n<p>hello</p>\n'),
        ([]),
        id="self_closing_custom_block",
    ),
    pytest.param(
        ('{% component "calendar" %}\n<p>hello</p>\n{% endcomponent %}\n'),
        ([]),
        id="closed_custom_block",
    ),
    pytest.param("{% #card %}\n<p>hello</p>\n{% /card %}\n", [], id="closed_hash_block"),
    pytest.param("{% /card-footer %}{% /card.footer %}", [], id="hash_block_of_a_longer_name"),
    pytest.param("{% /navXitem %}", [], id="dot_in_the_name_of_a_hash_block"),
    pytest.param(
        "{% #card %}\n<p>hello</p>\n",
        [
            {
                "code": "T038",
                "line": "1:0",
                "match": "{% #card %}",
                "message": "Block tag has no matching end tag.",
            }
        ],
        id="unclosed_hash_block",
    ),
    pytest.param(
        "{% card %}\n<p>hello</p>\n{% /card %}\n",
        [
            {
                "code": "T038",
                "line": "3:0",
                "match": "{% /card %}",
                "message": "End tag has no matching block tag.",
            }
        ],
        id="tag_without_the_hash_opens_nothing",
    ),
    pytest.param(
        "{% #card %}\n<p>hello</p>\n{% /card %}\n{% /card %}\n",
        [
            {
                "code": "T038",
                "line": "4:0",
                "match": "{% /card %}",
                "message": "End tag has no matching block tag.",
            }
        ],
        id="hash_block_closed_twice",
    ),
]


@pytest.mark.parametrize(("source", "expected"), custom_blocks_test_data)
def test_custom_blocks(source: str, expected: list[LintError]) -> None:
    config = Config(
        "dummy/source.html", profile="django", custom_blocks="component,#card,#nav.item"
    )
    filename = "test.html"
    output = linter(config, source, filename, filename)

    lint_printer(source, expected, output[filename])

    mismatch = (
        *(x for x in output[filename] if x not in expected),
        *(x for x in expected if x not in output[filename]),
    )
    assert not mismatch


@pytest.mark.parametrize(
    ("source", "profile"),
    [("{{#tr}}x{{/tr}}\n", "handlebars"), ("{% if a %}x{% endif %}\n", "django")],
)
def test_ignored_blocks_are_paired(source: str, profile: str) -> None:
    config = Config("dummy/source.html", profile=profile, ignore_blocks="tr,if")
    filename = "test.html"
    output = linter(config, source, filename, filename)

    lint_printer(source, [], output[filename])
    assert not output[filename]
