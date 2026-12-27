"""Test html span tag.

uv run pytest tests/test_html/test_tag_span.py
"""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

import pytest

from djlint.formatter.indent import indent_html
from djlint.reformat import formatter
from tests.conftest import printer

if TYPE_CHECKING:
    from djlint.settings import Config

test_data = [
    pytest.param(
        ('<span class="icon has-text-grey is-large "><i class="fas fa-lg fa-star"></i></span>\n'),
        ('<span class="icon has-text-grey is-large"><i class="fas fa-lg fa-star"></i></span>\n'),
        id="icon",
    ),
    pytest.param(
        (
            '<div class="hi">\n'
            '    <div class="poor">\n'
            '        <p class="format">\n'
            "            <strong>H</strong>ello stranger, <strong>do not wrap span</strong>, <strong>pls</strong>.\n"
            '            <span class="big">H</span>ello stranger, <strong>do not wrap span</strong>, <span class="big">pls</span>.\n'
            "        </p>\n"
            "    </div>\n"
            "</div>\n"
        ),
        (
            '<div class="hi">\n'
            '    <div class="poor">\n'
            '        <p class="format">\n'
            "            <strong>H</strong>ello stranger, <strong>do not wrap span</strong>, <strong>pls</strong>.\n"
            '            <span class="big">H</span>ello stranger, <strong>do not wrap span</strong>, <span class="big">pls</span>.\n'
            "        </p>\n"
            "    </div>\n"
            "</div>\n"
        ),
        id="span is an inline tag (issue 171)",
    ),
    pytest.param(
        ("<p><p><span><strong>asdf</strong><br></span></p></p>\n"),
        (
            "<p>\n"
            "    <p>\n"
            "        <span><strong>asdf</strong>\n"
            "            <br>\n"
            "        </span>\n"
            "    </p>\n"
            "</p>\n"
        ),
        id="nested string",
    ),
    pytest.param(
        ("<ul>\n    <li>\n        <span>C</span> <a>D</a> <strong>Q</strong>\n    </li>\n</ul>\n"),
        ("<ul>\n    <li>\n        <span>C</span> <a>D</a> <strong>Q</strong>\n    </li>\n</ul>\n"),
        id="more_strings",
    ),
    pytest.param(
        ("{% if this %}<p>Text <span>text</span></p>{% endif %}\n"),
        ("{% if this %}<p>Text <span>text</span></p>{% endif %}\n"),
        id="span_leading_text",
    ),
    pytest.param(
        (
            "<p>\n"
            '    <span class="badge">New</span> You can now use <strong>this feature</strong>\n'
            "</p>\n"
        ),
        (
            "<p>\n"
            '    <span class="badge">New</span> You can now use <strong>this feature</strong>\n'
            "</p>\n"
        ),
        id="span_text_strong",
    ),
    pytest.param(
        (
            "{% block content %}\n"
            "    <span></span>{% blocktrans %}<div></div>{% endblocktrans %}\n"
            "    {% endblock content %}\n"
        ),
        (
            "{% block content %}\n"
            "    <span></span>{% blocktrans %}<div></div>{% endblocktrans %}\n"
            "{% endblock content %}\n"
        ),
        id="span_with_template",
    ),
    pytest.param(
        (
            "<table>\n"
            "    <tr>\n"
            "        <th>End Date:</th>\n"
            "        <td>\n"
            '            <a href="">\n'
            '                <span><i class=""></i>\n'
            "                    Expires in {{ allocation.expires_in }} day{{ allocation.expires_in|pluralize }} - Click to renew\n"
            "                </span>\n"
            "            </a>\n"
            "        </td>\n"
            "    </tr>\n"
            "</table>\n"
        ),
        (
            "<table>\n"
            "    <tr>\n"
            "        <th>End Date:</th>\n"
            "        <td>\n"
            '            <a href="">\n'
            '                <span><i class=""></i>\n'
            "                    Expires in {{ allocation.expires_in }} day{{ allocation.expires_in|pluralize }} - Click to renew\n"
            "                </span>\n"
            "            </a>\n"
            "        </td>\n"
            "    </tr>\n"
            "</table>\n"
        ),
        id="inline_child_before_text",
    ),
    pytest.param(
        (
            "<div>\n"
            '    <a href="/">\n'
            "        <span>\n"
            "            Read more\n"
            "        </span></a>\n"
            "    <p>text</p>\n"
            "</div>\n"
            "<p>after</p>\n"
        ),
        (
            "<div>\n"
            '    <a href="/">\n'
            "        <span>Read more </span></a>\n"
            "    <p>text</p>\n"
            "</div>\n"
            "<p>after</p>\n"
        ),
        id="closes_two_tags_on_one_line",
    ),
    pytest.param(
        (
            "<ul>\n"
            "    <li>\n"
            "        <strong>Please report it through our\n"
            '            <a href="/bounty">Bug Bounty Program</a></strong>,\n'
            "        which explains how.\n"
            "    </li>\n"
            "    <li>text</li>\n"
            "</ul>\n"
        ),
        (
            "<ul>\n"
            "    <li>\n"
            "        <strong>Please report it through our\n"
            '            <a href="/bounty">Bug Bounty Program</a></strong>,\n'
            "        which explains how.\n"
            "    </li>\n"
            "    <li>text</li>\n"
            "</ul>\n"
        ),
        id="whole_tag_and_a_close_before_text",
    ),
    pytest.param(
        (
            "{% if x %}\n"
            '    <a href="/">\n'
            "        <b>\n"
            "            <span>\n"
            "                Read more\n"
            "            </span></b></a>\n"
            "    <p>text</p>\n"
            "{% endif %}\n"
        ),
        (
            "{% if x %}\n"
            '    <a href="/">\n'
            "        <b>\n"
            "            <span>Read more </span></b></a>\n"
            "    <p>text</p>\n"
            "{% endif %}\n"
        ),
        id="closes_three_tags_on_one_line_in_a_block",
    ),
    pytest.param(
        (
            "<div>\n"
            "{% if outer %}\n"
            "{% if inner %}\n"
            "<span>\n"
            "</span></div>{% endif %} tail\n"
            "<p>after</p>\n"
            "{% endif %}\n"
        ),
        (
            "<div>\n"
            "    {% if outer %}\n"
            "        {% if inner %}\n"
            "            <span></span></div>{% endif %} tail\n"
            "        <p>after</p>\n"
            "    {% endif %}\n"
        ),
        id="closes_two_tags_and_a_block_on_one_line",
    ),
    pytest.param(
        ("<div>\n<b>\ntext</b><span>\n<br>\n</span>\n<p>after</p>\n</div>\n"),
        (
            "<div>\n"
            "    <b>\n"
            "        text</b><span>\n"
            "        <br>\n"
            "    </span>\n"
            "    <p>after</p>\n"
            "</div>\n"
        ),
        id="closes_a_tag_and_opens_another",
    ),
    pytest.param(
        (
            "<div>\n"
            "    <p>\n"
            "        Sign in with\n"
            '        <a href="/saml">SAML\n'
            '            authentication</a>, <a href="/ldap">LDAP\n'
            "            sync</a>, or a\n"
            "        password.\n"
            "    </p>\n"
            "    <p>after</p>\n"
            "</div>\n"
        ),
        (
            "<div>\n"
            "    <p>\n"
            "        Sign in with\n"
            '        <a href="/saml">SAML\n'
            '            authentication</a>, <a href="/ldap">LDAP\n'
            "            sync</a>, or a\n"
            "        password.\n"
            "    </p>\n"
            "    <p>after</p>\n"
            "</div>\n"
        ),
        id="link_ends_and_the_next_one_starts",
    ),
    pytest.param(
        (
            "<div>\n"
            "<em>\n"
            "<strong>\n"
            "text</strong>{% if x %}text{% endif %}</em>\n"
            "<p>after</p>\n"
            "</div>\n"
        ),
        (
            "<div>\n"
            "    <em>\n"
            "        <strong>text</strong>{% if x %}text{% endif %}</em>\n"
            "    <p>after</p>\n"
            "</div>\n"
        ),
        id="whole_tag_and_block_before_a_close",
    ),
    pytest.param(
        ("<div>\n{% if x %}\ntext\n{% endif %}<em>text</em>\n<p>after</p>\n</div>\n"),
        (
            "<div>\n"
            "    {% if x %}\n"
            "        text\n"
            "    {% endif %}<em>text</em>\n"
            "    <p>after</p>\n"
            "</div>\n"
        ),
        id="whole_tag_after_a_block",
    ),
    pytest.param(
        (
            "<div>\n"
            "<b>\n"
            "{% if x %}\n"
            "text\n"
            "{% endif %}text</b><span>\n"
            "<br>\n"
            "</span>\n"
            "<p>after</p>\n"
            "</div>\n"
        ),
        (
            "<div>\n"
            "    <b>\n"
            "        {% if x %}\n"
            "            text\n"
            "        {% endif %}text</b><span>\n"
            "        <br>\n"
            "    </span>\n"
            "    <p>after</p>\n"
            "</div>\n"
        ),
        id="closes_a_block_and_a_tag_and_opens_another",
    ),
    pytest.param(
        (
            "<div>\n"
            "{% for y in x %}\n"
            "{% if y %}\n"
            "<br>\n"
            "{% endif %}{% endfor %}text\n"
            "<p>after</p>\n"
            "</div>\n"
        ),
        (
            "<div>\n"
            "    {% for y in x %}\n"
            "        {% if y %}\n"
            "            <br>\n"
            "        {% endif %}{% endfor %}text\n"
            "    <p>after</p>\n"
            "</div>\n"
        ),
        id="closes_two_blocks_before_text",
    ),
    pytest.param(
        (
            "<div>\n"
            "{% if x %}\n"
            "<i>\n"
            "<b>\n"
            "{% endif %}text</b></i><span>\n"
            "<br>\n"
            "</span>\n"
            "<p>after</p>\n"
            "</div>\n"
        ),
        (
            "<div>\n"
            "    {% if x %}\n"
            "        <i>\n"
            "            <b>\n"
            "    {% endif %}text</b></i><span>\n"
            "        <br>\n"
            "    </span>\n"
            "    <p>after</p>\n"
            "</div>\n"
        ),
        id="closes_a_block_and_the_tags_left_open_in_it",
    ),
    pytest.param(
        (
            "{% if x %}\n"
            "{% if y %}\n"
            "<div>\n"
            "{% else %}\n"
            '<div class="a">\n'
            "{% endif %}{% endif %}text\n"
            "<p>after</p>\n"
            "</div>\n"
        ),
        (
            "{% if x %}\n"
            "    {% if y %}\n"
            "        <div>\n"
            "    {% else %}\n"
            '        <div class="a">\n'
            "    {% endif %}{% endif %}text\n"
            "<p>after</p>\n"
            "</div>\n"
        ),
        id="closes_two_blocks_whose_branches_open_a_tag",
    ),
    pytest.param(
        (
            "{% if x %}\n"
            "{% if y %}\n"
            "<br>\n"
            '{% endif %}{# {% endif %} {# #}{{ "{% endif %}" }}\n'
            "<p>after</p>\n"
            "{% endif %}\n"
        ),
        (
            "{% if x %}\n"
            "    {% if y %}\n"
            "        <br>\n"
            '    {% endif %}{# {% endif %} {# #}{{ "{% endif %}" }}\n'
            "    <p>after</p>\n"
            "{% endif %}\n"
        ),
        id="closes_a_block_before_end_tags_that_are_text",
    ),
]


@pytest.mark.parametrize(("source", "expected"), test_data)
def test_base(source: str, expected: str, basic_config: Config) -> None:
    output = formatter(basic_config, source)

    printer(expected, source, output)
    assert expected == output
    assert formatter(basic_config, output) == output


def test_a_line_of_inline_tags_before_a_block_is_indented_at_once(django_config: Config) -> None:
    """Twelve spans before a "<div>" on one line never finished.

    The formatter keeps such a line when a stray quote, as in `"=""`, hides
    its tags from the tokenizer, and the pattern for a line of inline tags
    tried every way to split it.
    """
    line = "<span>x</span> " * 30 + "<div>"

    started = time.perf_counter()
    indented, _ = indent_html(line, django_config)

    assert indented.startswith("<span>x</span> <span>x</span>")
    assert time.perf_counter() - started < 1
