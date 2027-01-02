"""Test django comment tag.

uv run pytest tests/test_django/test_comments.py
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
        ("{# comment #}{% if this %}<div></div>{% endif %}"),
        ("{# comment #}\n{% if this %}<div></div>{% endif %}\n"),
        id="dj_comments_tag",
    ),
    pytest.param(
        ('{% comment "Optional note" %}{{ body }}{% endcomment %}'),
        ('{% comment "Optional note" %}{{ body }}{% endcomment %}\n'),
        id="multi_line",
    ),
    pytest.param(
        (
            '<div class="hi">\n'
            '    <div class="poor">\n'
            '        <p class="format">\n'
            "            Lorem ipsum dolor\n"
            '            <span class="bold">sit</span>\n'
            "            amet\n"
            "        </p>\n"
            '        <img src="./pic.jpg">\n'
            "    </div>\n"
            '    <script src="file1.js"></script>\n'
            '    {% comment %} <script src="file2.js"></script>\n'
            '    <script src="file3.js"></script> {% endcomment %}\n'
            '    <script src="file4.js"></script>\n'
            "</div>"
        ),
        (
            '<div class="hi">\n'
            '    <div class="poor">\n'
            '        <p class="format">\n'
            "            Lorem ipsum dolor\n"
            '            <span class="bold">sit</span>\n'
            "            amet\n"
            "        </p>\n"
            '        <img src="./pic.jpg">\n'
            "    </div>\n"
            '    <script src="file1.js"></script>\n'
            '    {% comment %} <script src="file2.js"></script>\n'
            '    <script src="file3.js"></script> {% endcomment %}\n'
            '    <script src="file4.js"></script>\n'
            "</div>\n"
        ),
        id="nested_multi_line",
    ),
    pytest.param(
        (
            '<div class="hi">\n'
            '    <div class="poor">\n'
            "        {# djlint:off #}\n"
            '        <p class="format">\n'
            '            Lorem ipsum dolor <span class="bold">sit</span> amet\n'
            "        </p>\n"
            "        {# djlint:on #}\n"
            '        <img src="./pic.jpg">\n'
            "    </div>\n"
            "    <ul>\n"
            "        {% for i in items %}\n"
            "            <li>item {{i}}</li>\n"
            "            {% if i > 10 %}{% endif %}\n"
            "            <li>item {{i}}</li>\n"
            "        {% endfor %}\n"
            "    </ul>\n"
            "</div>"
        ),
        (
            '<div class="hi">\n'
            '    <div class="poor">\n'
            "        {# djlint:off #}\n"
            '        <p class="format">\n'
            '            Lorem ipsum dolor <span class="bold">sit</span> amet\n'
            "        </p>\n"
            "        {# djlint:on #}\n"
            '        <img src="./pic.jpg">\n'
            "    </div>\n"
            "    <ul>\n"
            "        {% for i in items %}\n"
            "            <li>item {{ i }}</li>\n"
            "            {% if i > 10 %}{% endif %}\n"
            "            <li>item {{ i }}</li>\n"
            "        {% endfor %}\n"
            "    </ul>\n"
            "</div>\n"
        ),
        id="djlint_comment",
    ),
    pytest.param(
        (
            "<html>\n"
            "    <head>\n"
            '        <script src="file1.js"></script>\n'
            "        {% comment %}\n"
            '        <script src="file2.js"></script>\n'
            '        <script src="file3.js"></script>\n'
            '        <script src="file4.js"></script>\n'
            "        {% endcomment %}\n"
            '        <script src="file5.js"></script>\n'
            "    </head>\n"
            "    <body></body>\n"
            "</html>"
        ),
        (
            "<html>\n"
            "    <head>\n"
            '        <script src="file1.js"></script>\n'
            "        {% comment %}\n"
            '        <script src="file2.js"></script>\n'
            '        <script src="file3.js"></script>\n'
            '        <script src="file4.js"></script>\n'
            "        {% endcomment %}\n"
            '        <script src="file5.js"></script>\n'
            "    </head>\n"
            "    <body></body>\n"
            "</html>\n"
        ),
        id="comment_around_script",
    ),
    pytest.param(
        ("{# <div></div> #}\n{% if this %}<div></div>{% endif %}"),
        ("{# <div></div> #}\n{% if this %}<div></div>{% endif %}\n"),
        id="inline_comment",
    ),
    pytest.param(
        "{# comment with url <https://example.com/> #}",
        "{# comment with url <https://example.com/> #}\n",
        id="issue_2223",
    ),
    pytest.param(
        (
            "{% comment %}\n"
            "    Consult `Django's forms documentation\n"
            "    <http://docs.djangoproject.com/en/dev/topics/forms/>`_ for\n"
            "    information on how to display this in a template.\n"
            "{% endcomment %}\n"
            "<p>hello</p>\n"
        ),
        (
            "{% comment %}\n"
            "    Consult `Django's forms documentation\n"
            "    <http://docs.djangoproject.com/en/dev/topics/forms/>`_ for\n"
            "    information on how to display this in a template.\n"
            "{% endcomment %}\n"
            "<p>hello</p>\n"
        ),
        id="issue_2244_url_in_comment_block",
    ),
    pytest.param(
        (
            "<div>\n"
            "    {% if 1 %}\n"
            '        <div class="{% if 1 %}class {% else %} class {% endif %}">\n'
            '            <div class="class"\n'
            '                 data-parameters="{#?@ViewBag.DefaultFilters#}"\n'
            '                 data-target="profile-{{ profile_type }}-{{ profile_id }}"></div>\n'
            "        </div>\n"
            "    {% endif %}"
        ),
        (
            "<div>\n"
            "    {% if 1 %}\n"
            '        <div class="{% if 1 %}class {% else %} class {% endif %}">\n'
            '            <div class="class"\n'
            '                 data-parameters="{#?@ViewBag.DefaultFilters#}"\n'
            '                 data-target="profile-{{ profile_type }}-{{ profile_id }}"></div>\n'
            "        </div>\n"
            "    {% endif %}\n"
        ),
        id="nested_inline_comment",
    ),
    pytest.param(
        (
            '<div class="x" {# note #}>t</div>\n'
            "<div {# note #}>t</div>\n"
            '<img src="a.png" {# note #} />\n'
            '<script {# a -#} type="text/javascript"></script>\n'
            "<div {% comment %}note{% endcomment %}>t</div>\n"
        ),
        (
            '<div class="x" {# note #}>t</div>\n'
            "<div {# note #}>t</div>\n"
            '<img src="a.png" {# note #} />\n'
            '<script {# a -#} type="text/javascript"></script>\n'
            "<div {% comment %}note{% endcomment %}>t</div>\n"
        ),
        id="a_comment_ending_the_attributes_is_kept",
    ),
    pytest.param(
        (
            "<div>\n"
            "    {% if a %}{# one\n"
            "      two\n"
            "    #}\n"
            "    <p>x</p>\n"
            "    {% endif %}{# three\n"
            "    four #}\n"
            "    <p>{{ y }}{# five\n"
            "    six #}</p>\n"
            "</div>\n"
        ),
        (
            "<div>\n"
            "    {% if a %}{# one\n"
            "      two\n"
            "    #}\n"
            "        <p>x</p>\n"
            "    {% endif %}{# three\n"
            "    four #}\n"
            "    <p>\n"
            "        {{ y }}{# five\n"
            "    six #}\n"
            "    </p>\n"
            "</div>\n"
        ),
        id="multiline_comment_after_a_tag_is_left_alone",
    ),
    pytest.param(
        ("<div>\n    {% for a in b %}{# one\n    two #}<p>x</p>{% endfor %}\n</div>\n"),
        ("<div>\n    {% for a in b %}{# one\n    two #}<p>x</p>{% endfor %}\n</div>\n"),
        id="block_closed_on_the_last_line_of_a_comment",
    ),
    pytest.param(
        ("<div>\n{% if a %} <!-- one\ntwo -->\n<p>x</p>\n{% endif %}\n</div>\n"),
        ("<div>\n    {% if a %} <!-- one\ntwo -->\n        <p>x</p>\n    {% endif %}\n</div>\n"),
        id="html_comment_opened_after_a_block_tag",
    ),
    pytest.param(
        ("<div>\n{% if a %} {# one\ntwo #}\n<p>x</p>\n{% endif %}\n</div>\n"),
        ("<div>\n    {% if a %} {# one\ntwo #}\n        <p>x</p>\n    {% endif %}\n</div>\n"),
        id="comment_opened_after_a_block_tag",
    ),
    pytest.param(
        (
            "<div>\n"
            "{% if a %} {% comment %} one\n"
            "two {% endcomment %}\n"
            "<p>x</p>\n"
            "{% endif %}\n"
            "</div>\n"
        ),
        (
            "<div>\n"
            "    {% if a %} {% comment %} one\n"
            "        two {% endcomment %}\n"
            "        <p>x</p>\n"
            "    {% endif %}\n"
            "</div>\n"
        ),
        id="comment_tag_opened_after_a_block_tag",
    ),
    pytest.param(
        ("<div>\n{% if a %} <pre> one\ntwo </pre>\n<p>x</p>\n{% endif %}\n</div>\n"),
        (
            "<div>\n"
            "    {% if a %} <pre> one\n"
            "two </pre>\n"
            "        <p>x</p>\n"
            "    {% endif %}\n"
            "</div>\n"
        ),
        id="pre_opened_after_a_block_tag",
    ),
    pytest.param(
        ("<div>\n{% for a in b %}\n<p>x</p>\n{% endfor %} {# one\ntwo #}\n<p>y</p>\n</div>\n"),
        (
            "<div>\n"
            "    {% for a in b %}\n"
            "        <p>x</p>\n"
            "    {% endfor %} {# one\n"
            "two #}\n"
            "    <p>y</p>\n"
            "</div>\n"
        ),
        id="comment_opened_after_an_end_tag",
    ),
    pytest.param(
        (
            "<div>\n"
            "{% if a %}\n"
            "<p>x</p>\n"
            "{% endif %}{% if b %} {# one\n"
            "two #}\n"
            "<p>y</p>\n"
            "{% endif %}\n"
            "</div>\n"
        ),
        (
            "<div>\n"
            "    {% if a %}\n"
            "        <p>x</p>\n"
            "    {% endif %}{% if b %} {# one\n"
            "two #}\n"
            "        <p>y</p>\n"
            "    {% endif %}\n"
            "</div>\n"
        ),
        id="comment_opened_after_a_block_closed_and_another_opened",
    ),
    pytest.param(
        ("<div>\n{% if a %}\n{# one\ntwo #}{% endif %}{# three\nfour #}\n<p>x</p>\n</div>\n"),
        (
            "<div>\n"
            "    {% if a %}\n"
            "        {# one\n"
            "two #}{% endif %}{# three\n"
            "four #}\n"
            "    <p>x</p>\n"
            "</div>\n"
        ),
        id="block_closed_between_two_comments",
    ),
    pytest.param(
        (
            "<div>\n"
            "{% if a %}\n"
            "{# one\n"
            'two #}{% if b %}{{ "?>" }}{% endif %}\n'
            "<p>x</p>\n"
            "{% endif %}\n"
            "</div>\n"
        ),
        (
            "<div>\n"
            "    {% if a %}\n"
            "        {# one\n"
            'two #}{% if b %}{{ "?>" }}{% endif %}\n'
            "        <p>x</p>\n"
            "    {% endif %}\n"
            "</div>\n"
        ),
        id="block_end_in_a_string_closes_nothing",
    ),
    pytest.param(
        (
            "<div>\n"
            "{% if a %}\n"
            "{# one\n"
            'two #}{% if b %}{{ "#}" }}{% endif %}\n'
            "<p>x</p>\n"
            "{% endif %}\n"
            "</div>\n"
        ),
        (
            "<div>\n"
            "    {% if a %}\n"
            "        {# one\n"
            'two #}{% if b %}{{ "#}" }}{% endif %}\n'
            "        <p>x</p>\n"
            "    {% endif %}\n"
            "</div>\n"
        ),
        id="comment_end_in_a_string_closes_nothing",
    ),
    pytest.param(
        ('<div>\n{% if a %}\n{# one\ntwo {{ " #}{% endif %} " }}\n<p>x</p>\n</div>\n'),
        (
            "<div>\n"
            "    {% if a %}\n"
            "        {# one\n"
            'two {{ " #}{% endif %} " }}\n'
            "    <p>x</p>\n"
            "</div>\n"
        ),
        id="tag_text_in_a_comment_hides_no_end",
    ),
    pytest.param(
        ('<section>\n<div>\n<pre>\n{{ " </pre></div> }}\n<p>x</p>\n</section>\n'),
        ('<section>\n    <div>\n        <pre>\n{{ " </pre></div> }}\n    <p>x</p>\n</section>\n'),
        id="unmatched_quote_in_a_pre_hides_no_end",
    ),
    pytest.param(
        (
            "<style>@media print{#nav{display:none}}</style>\n"
            "<div>\n"
            '<script>var x="{#";</script>\n'
            "<p>x</p>\n"
            "</div>\n"
        ),
        (
            "<style>@media print{#nav{display:none}}</style>\n"
            "<div>\n"
            '    <script>var x="{#";</script>\n'
            "    <p>x</p>\n"
            "</div>\n"
        ),
        id="comment_marker_in_a_style_or_script_opens_nothing",
    ),
    pytest.param(
        ("<{% comment a %}  b>c</{% comment a %}>\n"),
        ("<{% comment a %} b>c</{% comment a %}>\n"),
        id="comment_that_nothing_closes_in_the_name_of_a_tag",
    ),
]


@pytest.mark.parametrize(("source", "expected"), test_data)
def test_base(source: str, expected: str, django_config: Config) -> None:
    output = formatter(django_config, source)

    printer(expected, source, output)
    assert expected == output
    assert formatter(django_config, output) == output
