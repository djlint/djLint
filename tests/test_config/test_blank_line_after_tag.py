"""Test for blank line after tag.

--blank-line-after-tag 'include,load'

uv run pytest tests/test_config/test_blank_line_after_tag.py
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from djlint.reformat import formatter
from tests.conftest import config_builder, printer

if TYPE_CHECKING:
    from typing import Any

test_data = [
    pytest.param(
        (
            '{% extends "nothing.html" %}{% load stuff %}{% load stuff 2 %}{% include "html_two.html" %}<div></div>'
        ),
        (
            '{% extends "nothing.html" %}\n'
            "\n"
            "{% load stuff %}\n"
            "{% load stuff 2 %}\n"
            "\n"
            '{% include "html_two.html" %}\n'
            "\n"
            "<div></div>\n"
        ),
        ({"blank_line_after_tag": "include,load, extends"}),
        id="one",
    ),
    pytest.param(
        (
            '<div class="tab-cnt">\n'
            '    <div class="tab-dta active" id="details">\n'
            '        <div class="em-grid">\n'
            '            {% include "pages/task/details_source.html.j2" %}\n'
            "\n"
            "        </div>\n"
            "    </div>\n"
            "</div>"
        ),
        (
            '<div class="tab-cnt">\n'
            '    <div class="tab-dta active" id="details">\n'
            '        <div class="em-grid">\n'
            '            {% include "pages/task/details_source.html.j2" %}\n'
            "        </div>\n"
            "    </div>\n"
            "</div>\n"
        ),
        ({"blank_line_after_tag": "include"}),
        id="blank_nested",
    ),
    pytest.param(
        ("{% block this %}\n{% load i18n %}\n{% endblock this %}"),
        ("{% block this %}\n    {% load i18n %}\n{% endblock this %}\n"),
        ({"blank_line_after_tag": "endblock  , junk,load "}),
        id="nested_indent",
    ),
    pytest.param(
        (
            "{% block include %}\n"
            "    {#    {% include 'common/sticky-topbar-hidden-nav.html' %}#}\n"
            "{% endblock %}\n"
        ),
        (
            "{% block include %}\n"
            "    {#    {% include 'common/sticky-topbar-hidden-nav.html' %}#}\n"
            "{% endblock %}\n"
        ),
        ({"blank_line_after_tag": "load, extends,endblock"}),
        id="test inside comment",
    ),
    pytest.param(
        (
            "{% blocktrans %}my words{% endblocktrans %}\n"
            "{% block body %}\n"
            "    <div></div>\n"
            "{% endblock body %}\n"
            "\n"
            "{% block js %}{% endblock %}"
        ),
        (
            "{% blocktrans %}my words{% endblocktrans %}\n"
            "{% block body %}\n"
            "    <div></div>\n"
            "{% endblock body %}\n"
            "\n"
            "{% block js %}{% endblock %}\n"
        ),
        ({"blank_line_after_tag": "endblock"}),
        id="endblock is not endblocktrans",
    ),
    pytest.param(
        (
            "<head>\n"
            "    <title>\n"
            "        {% block title %}My website{% endblock %}\n"
            "    </title>\n"
            "    {% block stylesheets %}{{ link_tags() }}{% endblock %}\n"
            "    {% block javascripts %}{{ script_tags() }}{% endblock %}\n"
            "</head>"
        ),
        (
            "<head>\n"
            "    <title>\n"
            "        {% block title %}My website{% endblock %}\n"
            "    </title>\n"
            "    {% block stylesheets %}{{ link_tags() }}{% endblock %}\n"
            "\n"
            "    {% block javascripts %}{{ script_tags() }}{% endblock %}\n"
            "</head>\n"
        ),
        ({"blank_line_after_tag": "endblock"}),
        id="issue_827_no_blank_line_before_decreased_indent",
    ),
    pytest.param(
        (
            "{% for item in items %}\n"
            "{{ item }}\n"
            "{% endfor %}\n"
            "<p></p>\n"
            "<p>\n"
            "{% for item in items %}\n"
            "{{ item }}\n"
            "{% endfor %}\n"
            "</p>\n"
        ),
        (
            "{% for item in items %}\n"
            "    {{ item }}\n"
            "{% endfor %}\n"
            "\n"
            "<p></p>\n"
            "<p>\n"
            "    {% for item in items %}\n"
            "        {{ item }}\n"
            "    {% endfor %}\n"
            "</p>\n"
        ),
        ({"blank_line_after_tag": "endfor"}),
        id="issue_2317_only_a_sibling_is_separated",
    ),
    pytest.param(
        ("{% extends nothing %}\n\n<div></div>\n"),
        ("{% extends nothing %}\n\n<div></div>\n"),
        ({"blank_line_after_tag": "load, extends", "preserve_blank_lines": True}),
        id="option should work with preserve blank lines",
    ),
    pytest.param(
        ("{% block %}stuff{% endblock %}\n\n{% block %}stuff{% endblock %}\n\n"),
        ("{% block %}stuff{% endblock %}\n\n{% block %}stuff{% endblock %}\n"),
        ({"blank_line_after_tag": "load, extends,     include     ,endblock "}),
        id="double block",
    ),
    pytest.param(
        (
            '{% include "pages/task/details/data_source.html.j2" %}\n'
            '{% include "pages/task/details/query_location.html.j2" %}\n'
            '{% include "pages/task/details/processing.html.j2" %}\n'
            '{% include "pages/task/details/destination.html.j2" %}\n'
        ),
        (
            '{% include "pages/task/details/data_source.html.j2" %}\n'
            '{% include "pages/task/details/query_location.html.j2" %}\n'
            '{% include "pages/task/details/processing.html.j2" %}\n'
            '{% include "pages/task/details/destination.html.j2" %}\n'
        ),
        ({"blank_line_after_tag": "   include     ,endblock "}),
        id="test multiple",
    ),
    pytest.param(
        ("{%- macro Foo() -%}\n  <div>foo</div>\n{%- endmacro -%}\n<p>after macro</p>\n"),
        ("{%- macro Foo() -%}\n    <div>foo</div>\n{%- endmacro -%}\n\n<p>after macro</p>\n"),
        ({"blank_line_after_tag": "endmacro"}),
        id="nunjucks whitespace control dash - after",
    ),
    pytest.param(
        (
            '<svg viewBox="0 0 24 24">\n'
            '  <path stroke-linecap="round" stroke-linejoin="round" d="\n'
            "  {% block svg_path %}\n"
            "  {% endblock svg_path %}\n"
            "\n"
            '  " />\n'
            "</svg>\n"
        ),
        (
            '<svg viewBox="0 0 24 24">\n'
            '    <path stroke-linecap="round" stroke-linejoin="round" d="\n'
            "  {% block svg_path %}\n"
            "  {% endblock svg_path %}\n"
            "\n"
            '  " />\n'
            "</svg>\n"
        ),
        ({"blank_line_after_tag": "endblock"}),
        id="endblock inside multiline attribute value",
    ),
    pytest.param(
        ("{% load static %}\n{% if x %}\n<p>hello</p>\n{% endif %}\n"),
        ("{% load static %}\n\n{% if x %}\n    <p>hello</p>\n{% endif %}\n"),
        ({"blank_line_after_tag": "load, ,"}),
        id="blank entries are dropped",
    ),
    pytest.param(
        ("<pre>{% load a %}<p>x</p></pre>"),
        ("<pre>{% load a %}<p>x</p></pre>\n"),
        ({"blank_line_after_tag": "load"}),
        id="a tag inside a pre is left where it is",
    ),
    pytest.param(
        ("<p>Hi {% if a %}x{% endif %}, bye</p>\n"),
        ("<p>Hi {% if a %}x{% endif %}, bye</p>\n"),
        ({"blank_line_after_tag": "endif"}),
        id="a tag inside a line of text is left where it is",
    ),
    pytest.param(
        ("{% if a %}x{% endif %} bye\n{% if a %}x{% endif %}\nbye\n"),
        ("{% if a %}x{% endif %} bye\n{% if a %}x{% endif %}\n\nbye\n"),
        ({"blank_line_after_tag": "endif"}),
        id="only a tag at the end of its line gets a blank line",
    ),
]


@pytest.mark.parametrize(("source", "expected", "args"), test_data)
def test_base(source: str, expected: str, args: dict[str, Any]) -> None:
    config = config_builder(args)
    output = formatter(config, source)

    printer(expected, source, output)
    assert expected == output
    assert output == formatter(config, output)
