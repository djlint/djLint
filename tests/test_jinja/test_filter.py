"""Test jinja filter blocks.

The contents of a filter block are what the filter gets, so they stay as written.

uv run pytest tests/test_jinja/test_filter.py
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
        (
            "<div>\n"
            '{% filter heading(2, id="a") %}\n'
            "  x\n"
            "      <b>y</b>\n"
            "{% endfilter %}\n"
            "<p>z</p>\n"
            "</div>\n"
        ),
        (
            "<div>\n"
            '    {% filter heading(2, id="a") %}\n'
            "  x\n"
            "      <b>y</b>\n"
            "{% endfilter %}\n"
            "    <p>z</p>\n"
            "</div>\n"
        ),
        id="tag_on_one_line",
    ),
    pytest.param(
        (
            "<div>\n"
            "{% filter heading(\n"
            "  2,\n"
            '        id="a",\n'
            ") %}\n"
            "  x\n"
            "      <b>y</b>\n"
            "{% endfilter %}\n"
            "<p>z</p>\n"
            "</div>\n"
        ),
        (
            "<div>\n"
            "    {% filter heading(\n"
            "        2,\n"
            '        id="a",\n'
            "    ) %}\n"
            "  x\n"
            "      <b>y</b>\n"
            "{% endfilter %}\n"
            "    <p>z</p>\n"
            "</div>\n"
        ),
        id="tag_on_several_lines",
    ),
    pytest.param(
        ("{% filter indent(\n4) %}x <b>\n  y</b>{% endfilter %}\n<p>z</p>\n"),
        ("{% filter indent(\n    4) %}x <b>\n  y</b>{% endfilter %}\n<p>z</p>\n"),
        id="contents_after_the_tag",
    ),
    pytest.param(
        ("{% filter indent(\n4) %}x{% endfilter %}\n<p>z</p>\n"),
        ("{% filter indent(\n    4) %}x{% endfilter %}\n<p>z</p>\n"),
        id="contents_on_the_last_line_of_the_tag",
    ),
    pytest.param(
        (
            "{% filter indent(\n"
            "4) %}\n"
            "  {% filter wordwrap(\n"
            "  9) %}\n"
            "  x\n"
            "  {% endfilter %}\n"
            "  y\n"
            "{% endfilter %}\n"
            "<p>z</p>\n"
        ),
        (
            "{% filter indent(\n"
            "    4) %}\n"
            "  {% filter wordwrap(\n"
            "  9) %}\n"
            "  x\n"
            "  {% endfilter %}\n"
            "  y\n"
            "{% endfilter %}\n"
            "<p>z</p>\n"
        ),
        id="nested",
    ),
    pytest.param(
        (
            "<div>\n"
            "{% filter indent(\n"
            "4) %}\n"
            "  {% filter wordwrap(\n"
            "  9) %}\n"
            "  x\n"
            "  {% endfilter %}\n"
            "      y\n"
            "{% endfilter %}\n"
            "<p>z</p>\n"
            "</div>\n"
        ),
        (
            "<div>\n"
            "    {% filter indent(\n"
            "        4) %}\n"
            "  {% filter wordwrap(\n"
            "  9) %}\n"
            "  x\n"
            "  {% endfilter %}\n"
            "      y\n"
            "{% endfilter %}\n"
            "    <p>z</p>\n"
            "</div>\n"
        ),
        id="nested_in_an_element",
    ),
    pytest.param(
        (
            "<div>\n"
            "{% filter indent(4) %}{% filter wordwrap(\n"
            "  9) %}x{% endfilter %}\n"
            "      y\n"
            "{% endfilter %}\n"
            "<p>z</p>\n"
            "</div>\n"
        ),
        (
            "<div>\n"
            "    {% filter indent(4) %}{% filter wordwrap(\n"
            "  9) %}x{% endfilter %}\n"
            "      y\n"
            "{% endfilter %}\n"
            "    <p>z</p>\n"
            "</div>\n"
        ),
        id="nested_in_a_tag_on_one_line",
    ),
    pytest.param(
        ("{% filter indent(\n4) %}x{% endfilter %}<!--\n  a\n-->\n"),
        ("{% filter indent(\n    4) %}x{% endfilter %}<!--\n  a\n-->\n"),
        id="comment_after_the_block",
    ),
    pytest.param(
        ("<!--\n  a\n--> {% filter indent(\n4) %}\n  x\n{% endfilter %}\n"),
        ("<!--\n  a\n--> {% filter indent(\n    4) %}\n  x\n{% endfilter %}\n"),
        id="comment_before_the_block",
    ),
    pytest.param(
        ("<div>\n<b>a</b>{% filter indent(\n4) %}\n  x\n{% endfilter %}\n<p>z</p>\n</div>\n"),
        (
            "<div>\n"
            "    <b>a</b>{% filter indent(\n"
            "    4) %}\n"
            "  x\n"
            "{% endfilter %}\n"
            "    <p>z</p>\n"
            "</div>\n"
        ),
        id="element_before_the_tag",
    ),
    pytest.param(
        ("<div>\n{% filter indent(\n4) %}{# {% endfilter %} #}{% endfilter %}\n<p>z</p>\n</div>\n"),
        (
            "<div>\n"
            "    {% filter indent(\n"
            "        4) %}{# {% endfilter %} #}{% endfilter %}\n"
            "    <p>z</p>\n"
            "</div>\n"
        ),
        id="comment_after_the_tag",
    ),
]


@pytest.mark.parametrize(("source", "expected"), test_data)
def test_base(source: str, expected: str, jinja_config: Config) -> None:
    output = formatter(jinja_config, source)

    printer(expected, source, output)
    assert expected == output
    assert output == formatter(jinja_config, output)
