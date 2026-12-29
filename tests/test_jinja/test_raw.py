"""Test jinja raw tag.

uv run pytest tests/test_jinja/test_raw.py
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
        ("<div>\n{% raw %}\n{% for a in b %}\n{% endraw %}\n</div>\n<p>after</p>\n"),
        (
            "<div>\n"
            "    {% raw %}\n"
            "        {% for a in b %}\n"
            "    {% endraw %}\n"
            "</div>\n"
            "<p>after</p>\n"
        ),
        id="a_tag_that_only_opens_a_block_does_not_indent_what_follows",
    ),
    pytest.param(
        ("<div>\n{%- raw -%}\n{% for a in b %}\n{%- endraw -%}\n</div>\n<p>after</p>\n"),
        (
            "<div>\n"
            "    {%- raw -%}\n"
            "        {% for a in b %}\n"
            "    {%- endraw -%}\n"
            "</div>\n"
            "<p>after</p>\n"
        ),
        id="with_whitespace_control",
    ),
    pytest.param(
        (
            "<ul>\n"
            "{% for a in b %}\n"
            "<li>\n"
            "{% raw %}\n"
            "{% endfor %}\n"
            "{% endraw %}\n"
            "</li>\n"
            "{% endfor %}\n"
            "</ul>\n"
        ),
        (
            "<ul>\n"
            "    {% for a in b %}\n"
            "        <li>\n"
            "            {% raw %}\n"
            "                {% endfor %}\n"
            "            {% endraw %}\n"
            "        </li>\n"
            "    {% endfor %}\n"
            "</ul>\n"
        ),
        id="a_tag_that_only_closes_a_block_does_not_close_the_one_around",
    ),
    pytest.param(
        ("{% raw %}\n{% if x %}\n<p>a</p>\n{% endif %}\n{% endraw %}\n<p>after</p>\n"),
        (
            "{% raw %}\n"
            "    {% if x %}\n"
            "        <p>a</p>\n"
            "    {% endif %}\n"
            "{% endraw %}\n"
            "<p>after</p>\n"
        ),
        id="a_block_opened_and_closed_inside_is_laid_out_as_before",
    ),
    pytest.param(
        (
            "<div>\n"
            "    {% raw %}\n"
            "        {% if x %}\n"
            "            {#\n"
            "{% endif %}\n"
            "#}\n"
            "        {% endif %}\n"
            "    {% endraw %}\n"
            "</div>\n"
            "<p>after</p>\n"
        ),
        (
            "<div>\n"
            "    {% raw %}\n"
            "        {% if x %}\n"
            "            {#\n"
            "{% endif %}\n"
            "#}\n"
            "        {% endif %}\n"
            "    {% endraw %}\n"
            "</div>\n"
            "<p>after</p>\n"
        ),
        id="a_tag_in_a_comment_closes_nothing_opened_outside_it",
    ),
    pytest.param(
        (
            "<div>\n"
            "    {% raw %}\n"
            "        {% if x %}\n"
            '            {{ "\n'
            "{% endif %}\n"
            '" }}\n'
            "        {% endif %}\n"
            "    {% endraw %}\n"
            "</div>\n"
            "<p>after</p>\n"
        ),
        (
            "<div>\n"
            "    {% raw %}\n"
            "        {% if x %}\n"
            '            {{ "\n'
            "{% endif %}\n"
            '" }}\n'
            "        {% endif %}\n"
            "    {% endraw %}\n"
            "</div>\n"
            "<p>after</p>\n"
        ),
        id="nor_does_one_in_a_tag_written_across_lines",
    ),
]


@pytest.mark.parametrize(("source", "expected"), test_data)
def test_base(source: str, expected: str, jinja_config: Config) -> None:
    output = formatter(jinja_config, source)

    printer(expected, source, output)
    assert expected == output
