"""Test django verbatim tag.

uv run pytest tests/test_django/test_verbatim.py
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from djlint.reformat import formatter
from tests.conftest import printer

if TYPE_CHECKING:
    from djlint.settings import Config

test_data = [
    pytest.param(
        ("{% verbatim %}Still alive.{% endverbatim %}"),
        ("{% verbatim %}Still alive.{% endverbatim %}\n"),
        id="verbatim_tag",
    ),
    pytest.param(
        ("<div>\n{% verbatim %}\n{% if x %}\n{% endverbatim %}\n</div>\n<p>after</p>\n"),
        (
            "<div>\n"
            "    {% verbatim %}\n"
            "        {% if x %}\n"
            "    {% endverbatim %}\n"
            "</div>\n"
            "<p>after</p>\n"
        ),
        id="a_tag_that_only_opens_a_block_does_not_indent_what_follows",
    ),
    pytest.param(
        (
            "<ul>\n"
            "{% for a in b %}\n"
            "<li>\n"
            "{% verbatim %}\n"
            "{% endfor %}\n"
            "{% endverbatim %}\n"
            "</li>\n"
            "{% endfor %}\n"
            "</ul>\n"
        ),
        (
            "<ul>\n"
            "    {% for a in b %}\n"
            "        <li>\n"
            "            {% verbatim %}\n"
            "                {% endfor %}\n"
            "            {% endverbatim %}\n"
            "        </li>\n"
            "    {% endfor %}\n"
            "</ul>\n"
        ),
        id="a_tag_that_only_closes_a_block_does_not_close_the_one_around",
    ),
    pytest.param(
        (
            "<div>\n"
            "<p>Write {% verbatim %}{% if user %}{% endverbatim %} to start.</p>\n"
            "</div>\n"
            "<p>after</p>\n"
        ),
        (
            "<div>\n"
            "    <p>Write {% verbatim %}{% if user %}{% endverbatim %} to start.</p>\n"
            "</div>\n"
            "<p>after</p>\n"
        ),
        id="a_tag_shown_in_a_line_of_text",
    ),
    pytest.param(
        ("<div>\n{% verbatim %}\n{{#if a}}\n{% endverbatim %}\n</div>\n<p>after</p>\n"),
        (
            "<div>\n"
            "    {% verbatim %}\n"
            "        {{#if a}}\n"
            "    {% endverbatim %}\n"
            "</div>\n"
            "<p>after</p>\n"
        ),
        id="a_handlebars_tag_that_only_opens_a_block",
    ),
    pytest.param(
        (
            "<div>\n"
            "{% verbatim myblock %}\n"
            "{% if x %}\n"
            "{% endverbatim myblock %}\n"
            "</div>\n"
            "<p>after</p>\n"
        ),
        (
            "<div>\n"
            "    {% verbatim myblock %}\n"
            "        {% if x %}\n"
            "    {% endverbatim myblock %}\n"
            "</div>\n"
            "<p>after</p>\n"
        ),
        id="in_a_named_verbatim",
    ),
    pytest.param(
        ("{% verbatim %}\n{% if x %}\n<p>a</p>\n{% endif %}\n{% endverbatim %}\n<p>after</p>\n"),
        (
            "{% verbatim %}\n"
            "    {% if x %}\n"
            "        <p>a</p>\n"
            "    {% endif %}\n"
            "{% endverbatim %}\n"
            "<p>after</p>\n"
        ),
        id="a_block_opened_and_closed_inside_is_laid_out_as_before",
    ),
    pytest.param(
        (
            "<div>\n"
            "    {% verbatim %}\n"
            "        {% if x %}\n"
            "            <!--\n"
            "{% endif %}\n"
            "-->\n"
            "        {% endif %}\n"
            "    {% endverbatim %}\n"
            "</div>\n"
            "<p>after</p>\n"
        ),
        (
            "<div>\n"
            "    {% verbatim %}\n"
            "        {% if x %}\n"
            "            <!--\n"
            "{% endif %}\n"
            "-->\n"
            "        {% endif %}\n"
            "    {% endverbatim %}\n"
            "</div>\n"
            "<p>after</p>\n"
        ),
        id="a_tag_in_an_html_comment_closes_nothing_opened_outside_it",
    ),
    pytest.param(
        (
            "<div>\n"
            "    {% verbatim %}\n"
            "        {% if x %}\n"
            "            {% comment %}\n"
            "{% endif %}\n"
            "            {% endcomment %}\n"
            "        {% endif %}\n"
            "    {% endverbatim %}\n"
            "</div>\n"
            "<p>after</p>\n"
        ),
        (
            "<div>\n"
            "    {% verbatim %}\n"
            "        {% if x %}\n"
            "            {% comment %}\n"
            "{% endif %}\n"
            "            {% endcomment %}\n"
            "        {% endif %}\n"
            "    {% endverbatim %}\n"
            "</div>\n"
            "<p>after</p>\n"
        ),
        id="nor_does_one_in_a_comment_block",
    ),
]


@pytest.mark.parametrize(("source", "expected"), test_data)
def test_base(source: str, expected: str, django_config: Config) -> None:
    output = formatter(django_config, source)

    printer(expected, source, output)
    assert expected == output
