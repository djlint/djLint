"""Test jinja trans tags.

uv run pytest tests/test_jinja/test_trans.py
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from djlint.reformat import formatter
from tests.conftest import config_builder, printer

if TYPE_CHECKING:
    from typing import Any

    from djlint.settings import Config

test_data = [
    pytest.param(
        ("<div>\n    {% trans %}\n    <p>content</p>\n    {% endtrans %}\n</div>"),
        ("<div>\n    {% trans %}\n    <p>content</p>\n    {% endtrans %}\n</div>\n"),
        id="endtrans_keeps_indent_level",
    ),
    pytest.param(
        (
            "<section>\n"
            "    <div>\n"
            "        {% trans count=counter %}\n"
            "        text here\n"
            "        {% endtrans %}\n"
            "    </div>\n"
            "    <p>after</p>\n"
            "</section>"
        ),
        (
            "<section>\n"
            "    <div>\n"
            "        {% trans count=counter %}\n"
            "        text here\n"
            "        {% endtrans %}\n"
            "    </div>\n"
            "    <p>after</p>\n"
            "</section>\n"
        ),
        id="endtrans_does_not_shift_following_tags",
    ),
]


@pytest.mark.parametrize(("source", "expected"), test_data)
def test_base(source: str, expected: str, jinja_config: Config) -> None:
    output = formatter(jinja_config, source)

    printer(expected, source, output)
    assert expected == output


# A translation is looked up by the text of its block, so none of it may change.
kept = [
    pytest.param(
        "<div>\n<p>\n{% trans %}\nHello\n  world\n{% endtrans %}\n</p>\n</div>\n",
        ("<div>\n    <p>\n        {% trans %}\nHello\n  world\n{% endtrans %}\n    </p>\n</div>\n"),
        {},
        id="lines",
    ),
    pytest.param(
        "<div>\n<p>{% trans %}Hello\nworld{% endtrans %}</p>\n</div>\n",
        "<div>\n    <p>{% trans %}Hello\nworld{% endtrans %}</p>\n</div>\n",
        {},
        id="lines beside the tags",
    ),
    pytest.param(
        "<p>{% trans %}a<br/>b <a href='c'  id=d>&copy; e</a>{% endtrans %}</p>\n",
        "<p>{% trans %}a<br/>b <a href='c'  id=d>&copy; e</a>{% endtrans %}</p>\n",
        {},
        id="markup",
    ),
    pytest.param(
        "<div>\n{% trans count=n %}\n{{count}} item\n{% pluralize %}\n{{count}} items\n{% endtrans %}\n</div>\n",
        (
            "<div>\n"
            "    {% trans count=n %}\n"
            "{{count}} item\n"
            "{% pluralize %}\n"
            "{{count}} items\n"
            "{% endtrans %}\n"
            "</div>\n"
        ),
        {},
        id="plural",
    ),
    pytest.param(
        '<div>\n{% trans "a" %}\n<br/>\n{%- trans "b" -%}\nc<br/>\n{%- endtrans -%}\n</div>\n',
        (
            "<div>\n"
            '    {% trans "a" %}\n'
            "    <br />\n"
            '    {%- trans "b" -%}\n'
            "c<br/>\n"
            "{%- endtrans -%}\n"
            "</div>\n"
        ),
        {},
        id="after a tag without a block",
    ),
    pytest.param(
        (
            '<input title="{% trans %}a &copy;{% endtrans %}"'
            ' alt="{% trans %}b &copy;{% endtrans %}">\n'
        ),
        (
            '<input alt="{% trans %}b &copy;{% endtrans %}"'
            ' title="{% trans %}a &copy;{% endtrans %}">\n'
        ),
        {"sort_attributes": True, "max_attribute_length": 100},
        id="sorted attributes",
    ),
    pytest.param(
        "<div>\n{% trans trimmed %}\na<br/>\n{% endtrans %}\n</div>\n",
        "<div>\n    {% trans trimmed %}\n    a\n    <br />\n    {% endtrans %}\n</div>\n",
        {},
        id="trimmed is laid out",
    ),
    pytest.param(
        "<div>\n{% trans %}\na\n{% endtrans %}\n</div>\n",
        "<div>\n    {% trans %}\n        a\n    {% endtrans %}\n</div>\n",
        {"custom_blocks": "trans"},
        id="custom block is laid out",
    ),
]


@pytest.mark.parametrize(("source", "expected", "options"), kept)
def test_text(source: str, expected: str, options: dict[str, Any]) -> None:
    config = config_builder({"profile": "jinja", **options})
    output = formatter(config, source)

    printer(expected, source, output)
    assert expected == output
    assert formatter(config, output) == output
