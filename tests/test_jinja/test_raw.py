"""Test jinja raw tag.

uv run pytest tests/test_jinja/test_raw.py
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from djlint.reformat import formatter
from tests.conftest import config_builder, printer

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
    pytest.param(
        ("<div>\n{% raw %}\n{% if x %}\n{% else %}\n<p>a</p>\n{% endraw %}\n</div>\n"),
        (
            "<div>\n"
            "    {% raw %}\n"
            "        {% if x %}\n"
            "        {% else %}\n"
            "        <p>a</p>\n"
            "    {% endraw %}\n"
            "</div>\n"
        ),
        id="a_branch_of_a_block_that_is_not_closed_is_text_too",
    ),
    pytest.param(
        ("<p>Use {% raw %}{% else %}{% endraw %} for the rest.</p>\n<p>after</p>\n"),
        ("<p>Use {% raw %}{% else %}{% endraw %} for the rest.</p>\n<p>after</p>\n"),
        id="a_branch_of_no_block",
    ),
    pytest.param(
        (
            "{% raw %}\n"
            "{% if x %}\n"
            "<p>a</p>\n"
            "{% else %}\n"
            "<p>b</p>\n"
            "{% endif %}\n"
            "{% endfor %}\n"
            "{% endraw %}\n"
        ),
        (
            "{% raw %}\n"
            "    {% if x %}\n"
            "        <p>a</p>\n"
            "    {% else %}\n"
            "        <p>b</p>\n"
            "    {% endif %}\n"
            "    {% endfor %}\n"
            "{% endraw %}\n"
        ),
        id="a_whole_block_beside_a_stray_end_tag_keeps_its_branches",
    ),
    pytest.param(
        ("{% raw %}\n<!--\n{{\n-->\n{% if x %}\n}}\n{% endif %}\n{% endraw %}\n<p>after</p>\n"),
        (
            "{% raw %}\n"
            "    <!--\n"
            "{{\n"
            "-->\n"
            "    {% if x %}\n"
            "        }}\n"
            "    {% endif %}\n"
            "{% endraw %}\n"
            "<p>after</p>\n"
        ),
        id="a_tag_left_open_in_a_comment_does_not_reach_past_it",
    ),
    pytest.param(
        ("<div>\n    <p>Write {% raw %}{{ {% endraw %} to print.</p>\n</div>\n<p>after</p>\n"),
        ("<div>\n    <p>Write {% raw %}{{ {% endraw %} to print.</p>\n</div>\n<p>after</p>\n"),
        id="a_delimiter_that_opens_a_tag_alone",
    ),
    pytest.param(
        (
            "<div>\n"
            "    <p>Write {% raw %}{#{% endraw %} to comment.</p>\n"
            "</div>\n"
            "<p   class='a'>after</p>\n"
        ),
        (
            "<div>\n"
            "    <p>Write {% raw %}{#{% endraw %} to comment.</p>\n"
            "</div>\n"
            '<p class="a">after</p>\n'
        ),
        id="a_delimiter_that_opens_a_comment_alone",
    ),
    pytest.param(
        (
            "<div>\n"
            "{% raw %}\n"
            "<!-- {% if x %} -->\n"
            "{% endif %}\n"
            "{% endraw %}\n"
            "</div>\n"
            "<p>after</p>\n"
        ),
        (
            "<div>\n"
            "    {% raw %}\n"
            "        <!-- {% if x %} -->\n"
            "        {% endif %}\n"
            "    {% endraw %}\n"
            "</div>\n"
            "<p>after</p>\n"
        ),
        id="a_tag_in_a_comment_opens_nothing_for_one_outside_it",
    ),
    pytest.param(
        (
            "<div>\n"
            "{% raw %}\n"
            '{{ "}} {% if x %}" }}\n'
            '{{#with "}} {{/with}}"}}\n'
            "<p>a</p>\n"
            "{{/with}}\n"
            "{% endraw %}\n"
            "</div>\n"
        ),
        (
            "<div>\n"
            "    {% raw %}\n"
            '        {{ "}} {% if x %}" }}\n'
            '        {{#with "}} {{/with}}"}}\n'
            "            <p>a</p>\n"
            "        {{/with}}\n"
            "    {% endraw %}\n"
            "</div>\n"
        ),
        id="a_tag_in_a_string",
    ),
    pytest.param(
        ('<div>\n{% raw %}\n{{ "\n{% foo "bar" %}\n" }}\n{% endraw %}\n</div>\n'),
        ('<div>\n    {% raw %}\n        {{ "\n{% foo "bar" %}\n" }}\n    {% endraw %}\n</div>\n'),
        id="a_tag_with_quotes_in_a_string_written_across_lines",
    ),
    pytest.param(
        ('<div>\n{% raw %}\n{{!-- " --}} <p title="a">x</p>\n<p>b</p>\n{% endraw %}\n</div>\n'),
        (
            "<div>\n"
            "    {% raw %}\n"
            '        {{!-- " --}}\n'
            '        <p title="a">x</p>\n'
            "        <p>b</p>\n"
            "    {% endraw %}\n"
            "</div>\n"
        ),
        id="a_quote_in_a_handlebars_comment",
    ),
    pytest.param(
        ("<div>\n{% raw %}\n{{!-- }} {% if x %} --}}\n<p>b</p>\n{% endraw %}\n</div>\n"),
        (
            "<div>\n"
            "    {% raw %}\n"
            "        {{!-- }} {% if x %} --}}\n"
            "        <p>b</p>\n"
            "    {% endraw %}\n"
            "</div>\n"
        ),
        id="a_tag_in_a_handlebars_comment",
    ),
    pytest.param(
        ("{% raw %}\n{{!--\n{# --}} x\ninside\n{% endraw %}\nafter\n"),
        ("{% raw %}\n    {{!--\n{# --}} x\n    inside\n{% endraw %}\nafter\n"),
        id="a_comment_opened_in_a_handlebars_comment",
    ),
    pytest.param(
        ("<div>\n{% raw %}\n{#\n{{ #} {% if x %}\n{% endraw %}\n</div>\n"),
        ("<div>\n    {% raw %}\n        {#\n{{ #} {% if x %}\n    {% endraw %}\n</div>\n"),
        id="a_tag_after_a_comment_with_a_tag_left_open_in_it",
    ),
    pytest.param(
        ("<div>\n{% raw %}\n<!-- {{ --> {% if x %} {% endraw %}\n</div>\n"),
        ("<div>\n    {% raw %}\n        <!-- {{ --> {% if x %} {% endraw %}\n</div>\n"),
        id="a_tag_after_a_comment_on_one_line_with_a_tag_left_open_in_it",
    ),
    pytest.param(
        ("{% raw %}\n{% filter upper %}\n{{\n{% endfilter %}\n{% endraw %}\nafter\n"),
        ("{% raw %}\n    {% filter upper %}\n{{\n{% endfilter %}\n{% endraw %}\nafter\n"),
        id="a_tag_left_open_in_a_filter_does_not_hide_its_end",
    ),
    pytest.param(
        (
            "{% raw %}\n"
            "{% filter upper %}\n"
            "{% if x\n"
            "{% if y %}\n"
            "{% endfilter %}\n"
            "{% endraw %}\n"
            "after\n"
        ),
        (
            "{% raw %}\n"
            "    {% filter upper %}\n"
            "{% if x\n"
            "{% if y %}\n"
            "{% endfilter %}\n"
            "{% endraw %}\n"
            "after\n"
        ),
        id="a_tag_in_a_filter_opens_nothing",
    ),
    pytest.param(
        ("{% raw %}\n{% if foo {{ bar }} %}\nx\n{% endif %}\n{% endraw %}\n"),
        ("{% raw %}\n    {% if foo {{ bar }} %}\n        x\n    {% endif %}\n{% endraw %}\n"),
        id="an_output_tag_in_the_tag_of_a_whole_block",
    ),
    pytest.param(
        (
            "{% raw %}\n"
            "<!-- {# -->\n"
            "{% if x %}\n"
            "inside\n"
            "#}\n"
            "{% endif %}\n"
            "<!--\n"
            "{#\n"
            "-->\n"
            "{% if x %}\n"
            "inside\n"
            "#}\n"
            "{% endif %}\n"
            "{% endraw %}\n"
            "after\n"
        ),
        (
            "{% raw %}\n"
            "    <!-- {# -->\n"
            "    {% if x %}\n"
            "        inside\n"
            "        #}\n"
            "    {% endif %}\n"
            "    <!--\n"
            "{#\n"
            "-->\n"
            "    {% if x %}\n"
            "        inside\n"
            "        #}\n"
            "    {% endif %}\n"
            "{% endraw %}\n"
            "after\n"
        ),
        id="a_comment_left_open_in_an_html_comment_does_not_reach_past_it",
    ),
    pytest.param(
        (
            "<div>\n"
            "{% raw %}\n"
            "{#\n"
            "{% if x %}\n"
            "{% endraw %}\n"
            "</div>\n"
            "{# a\n"
            "comment #}\n"
            "<p>after</p>\n"
        ),
        (
            "<div>\n"
            "    {% raw %}\n"
            "        {#\n"
            "        {% if x %}\n"
            "    {% endraw %}\n"
            "</div>\n"
            "{# a\n"
            "comment #}\n"
            "<p>after</p>\n"
        ),
        id="a_comment_opened_alone_does_not_end_with_a_later_one",
    ),
    pytest.param(
        (
            "{% raw %}\n"
            "{% if x %}\n"
            "{#\n"
            "<script>\n"
            "let a = 1;\n"
            "{% endif %}\n"
            "</script>\n"
            "{% endraw %}\n"
            "#}\n"
            "after\n"
        ),
        (
            "{% raw %}\n"
            "    {% if x %}\n"
            "    {#\n"
            "    <script>\n"
            "let a = 1;\n"
            "{% endif %}\n"
            "    </script>\n"
            "{% endraw %}\n"
            "#}\n"
            "after\n"
        ),
        id="a_script_after_a_comment_opened_alone_is_read_as_one",
    ),
]


@pytest.mark.parametrize(("source", "expected"), test_data)
def test_base(source: str, expected: str, jinja_config: Config) -> None:
    output = formatter(jinja_config, source)

    printer(expected, source, output)
    assert expected == output


def test_a_string_with_an_end_tag_closes_no_handlebars_block() -> None:
    source = (
        '{% verbatim %}\n{{#with "}} {{/with}}"}}\n    a\n{{/with}}\n{% endverbatim %}\nafter\n'
    )

    output = formatter(config_builder({"profile": "handlebars"}), source)

    printer(source, source, output)
    assert source == output
