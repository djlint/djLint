"""Test jinja set tags.

uv run pytest tests/test_jinja/test_set.py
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
        '{% set dir = "example" %}\n{% set foo = dir %}',
        '{% set dir = "example" %}\n{% set foo = dir %}\n',
        id="shadow_builtin",
    ),
    pytest.param(
        '{% set x = print("Hello") %}',
        '{% set x = print("Hello") %}\n',
        id="do_not_execute_expression",
    ),
    pytest.param(
        "{% set card_title_1 = object %}",
        "{% set card_title_1 = object %}\n",
        id="object_context_var",
    ),
    pytest.param(
        (
            "<div>\n"
            "    <div>\n"
            "        {% set image_params = {\n"
            "            image: item.image,\n"
            "            lazy: loop.first\n"
            "        } %}\n"
            "    </div>\n"
            "</div>"
        ),
        (
            "<div>\n"
            "    <div>\n"
            "        {% set image_params = {\n"
            "            image: item.image,\n"
            "            lazy: loop.first\n"
            "        } %}\n"
            "    </div>\n"
            "</div>\n"
        ),
        id="nested_multiline_set_keeps_relative_indent",
    ),
    pytest.param(
        "{% set hero_content %}{% block hero %}{% endblock %}{% endset %}",
        "{% set hero_content %}{% block hero %}{% endblock %}{% endset %}\n",
        id="single_line_set_block_captures_verbatim",
    ),
    pytest.param(
        (
            "<div>\n"
            "    {% set hero_content %}{% block hero %}{% endblock %}{% endset %}\n"
            "    <p>after</p>\n"
            "</div>"
        ),
        (
            "<div>\n"
            "    {% set hero_content %}{% block hero %}{% endblock %}{% endset %}\n"
            "    <p>after</p>\n"
            "</div>\n"
        ),
        id="single_line_set_block_nested_in_html",
    ),
    pytest.param(
        (
            "{% set menu = menu_item(\n"
            "    title='title',\n"
            "    submenu=[\n"
            "        menu_item(\n"
            "            title='title',\n"
            "            submenu=[],\n"
            "        )\n"
            "    ],\n"
            ") %}"
        ),
        (
            "{% set menu = menu_item(\n"
            "    title='title',\n"
            "    submenu=[\n"
            "        menu_item(\n"
            "            title='title',\n"
            "            submenu=[],\n"
            "        )\n"
            "    ],\n"
            ") %}\n"
        ),
        id="nested_call_in_multiline_set_is_indented",
    ),
    pytest.param(
        (
            "<div>\n"
            "    {% set items = pick(\n"
            "        [1,\n"
            "            2]) %}\n"
            "    <p>after</p>\n"
            "</div>"
        ),
        (
            "<div>\n"
            "    {% set items = pick(\n"
            "        [1,\n"
            "            2]) %}\n"
            "    <p>after</p>\n"
            "</div>\n"
        ),
        id="multiline_set_closing_after_an_opener_restores_the_level",
    ),
    pytest.param(
        ('{% set style = style ~\n    "url(\'data:image/svg+xml," ~\n    icon ~\n    "\');" %}'),
        ('{% set style = style ~\n    "url(\'data:image/svg+xml," ~\n    icon ~\n    "\');" %}\n'),
        id="bracket_inside_a_string_in_multiline_set_opens_nothing",
    ),
    pytest.param(
        ("{% set x = outer(\n    build(inner(),\n        1),\n    2,\n) %}"),
        ("{% set x = outer(\n    build(inner(),\n        1),\n    2,\n) %}\n"),
        id="call_left_open_after_a_closed_one_in_multiline_set",
    ),
    pytest.param(
        ("{% set x = pair(\n    first(\n        1\n    ), second(\n        2\n    )\n) %}"),
        ("{% set x = pair(\n    first(\n        1\n    ), second(\n        2\n    )\n) %}\n"),
        id="line_closing_one_call_and_opening_another_in_multiline_set",
    ),
    pytest.param(
        ("{% set x = outer(\n    inner(\n        deep(\n            1\n        )),\n    2\n) %}"),
        ("{% set x = outer(\n    inner(\n        deep(\n            1\n        )),\n    2\n) %}\n"),
        id="line_closing_two_calls_in_multiline_set",
    ),
    pytest.param(
        ("{% set value = outer(inner(\n        1\n    ),\n    2\n) %}\n<p>after</p>"),
        ("{% set value = outer(inner(\n        1\n    ),\n    2\n) %}\n<p>after</p>\n"),
        id="two_calls_opened_on_the_set_line",
    ),
    pytest.param(
        ('<div>\n    {% set x = "((\ntext" %}\n    <p>after</p>\n</div>'),
        ('<div>\n    {% set x = "((\ntext" %}\n    <p>after</p>\n</div>\n'),
        id="string_across_lines_in_set_gets_no_indentation",
    ),
    pytest.param(
        ('<div>\n{% set x = "a\n   b" %}\n</div>'),
        ('<div>\n    {% set x = "a\n   b" %}\n</div>\n'),
        id="string_across_lines_in_set_keeps_its_whitespace",
    ),
    pytest.param(
        ('<div>\n{% set x = {\n"k": "a\n   b",\n"j": 1\n} %}\n</div>'),
        ('<div>\n    {% set x = {\n        "k": "a\n   b",\n        "j": 1\n    } %}\n</div>\n'),
        id="string_across_lines_in_a_set_dict_keeps_its_whitespace",
    ),
    pytest.param(
        ('<div>\n{{ f("a\n   b") }}\n</div>'),
        ('<div>\n    {{ f("a\n   b") }}\n</div>\n'),
        id="string_across_lines_in_a_call_keeps_its_whitespace",
    ),
    pytest.param(
        "{% set x = foo(\n) ~\n    bar %}",
        "{% set x = foo(\n) ~\n    bar %}\n",
        id="value_after_a_closed_call_stays_inside_the_set",
    ),
    pytest.param(
        '{% set x = "a" "b" %}', '{% set x = "a" "b" %}\n', id="adjacent_strings_stay_strings"
    ),
    pytest.param(
        ('<div>\n{% set x = [\n"a\\"]",\ny\n] %}\n</div>'),
        ('<div>\n    {% set x = [\n        "a\\"]",\n        y\n    ] %}\n</div>\n'),
        id="a bracket after an escaped quote in a set string is still in the string",
    ),
    pytest.param(
        '{% set phone = "\\+?\\d{3}-\\d{4}" %}',
        '{% set phone = "\\+?\\d{3}-\\d{4}" %}\n',
        id="backslashes_of_a_regex_are_kept",
    ),
    pytest.param(
        "{% set patterns = {'zip':'\\d{5}', 'math':['\\(x\\)', 'a\\/b']} %}",
        '{% set patterns = {"zip": "\\d{5}", "math": ["\\(x\\)", "a\\/b"]} %}\n',
        id="backslashes_in_a_dict_are_kept",
    ),
    pytest.param(
        r"{% set x = ['\\d \\\d', 'it\'s \d', 'a\n\tb'] %}",
        '{% set x = ["\\\\d \\\\\\d", "it\'s \\d", "a\\n\\tb"] %}\n',
        id="escaped_backslashes_and_quotes_are_told_apart",
    ),
    pytest.param(
        "{{ field('\\d+') }}", '{{ field("\\d+") }}\n', id="backslashes_in_a_call_are_kept"
    ),
    pytest.param(
        '{{ field("\\d+", "\\8") }}',
        '{{ field("\\d+", "\\8") }}\n',
        id="backslashes_in_a_call_with_several_arguments_are_kept",
    ),
    pytest.param(
        '{% set x = ["\\1", "\\08"] %}',
        '{% set x = ["\\1", "\\08"] %}\n',
        id="octal_escapes_are_kept",
    ),
    pytest.param(
        '<a title="{{ field("\\d+", x) }}"></a>',
        "<a title=\"{{ field('\\d+', x) }}\"></a>\n",
        id="backslashes_in_a_call_in_an_attribute_are_kept",
    ),
    pytest.param(
        '{% set x = ["\\u29f7", "\\d"] %}',
        '{% set x = ["\\u29f7", "\\d"] %}\n',
        id="the_escape_of_the_character_that_holds_a_backslash_is_kept",
    ),
    pytest.param(
        '{% set x = "\\\t\u29f7\\d" %}',
        '{% set x = "\\\t\u29f7\\d" %}\n',
        id="the_character_that_holds_a_backslash_is_kept",
    ),
    pytest.param(
        '{% set x = "\\\t\\u29f7" %}',
        '{% set x = "\\\t\\u29f7" %}\n',
        id="the_escape_of_the_character_that_holds_a_backslash_is_kept_after_a_held_one",
    ),
    pytest.param(
        '{% set x = "\\\t" %}',
        '{% set x = "\\\t" %}\n',
        id="a_backslash_before_a_tab_does_not_escape_the_escape_of_the_tab",
    ),
    pytest.param(
        r"{% set x = ['\ud83d\ude00', '\u00e9\x41', '\b\f\v\0'] %}",
        '{% set x = ["\\ud83d\\ude00", "\\u00e9\\x41", "\\b\\f\\v\\0"] %}\n',
        id="escapes_of_characters_are_kept",
    ),
    pytest.param(
        r"{{ field('\ud83d\ude00 \u00e9') }}",
        '{{ field("\\ud83d\\ude00 \\u00e9") }}\n',
        id="escapes_of_characters_in_a_call_are_kept",
    ),
    pytest.param("{% set x = () %}", "{% set x = () %}\n", id="issue_3294_empty_tuple"),
    pytest.param("{% set x = (1,2) %}", "{% set x = (1, 2) %}\n", id="tuple"),
    pytest.param("{% set x = 1,2 %}", "{% set x = 1, 2 %}\n", id="tuple_without_parentheses"),
    pytest.param(
        "{% set x = (1, 2), (3,) %}", "{% set x = (1, 2), (3,) %}\n", id="tuple_of_tuples"
    ),
]


@pytest.mark.parametrize(("source", "expected"), test_data)
def test_base(source: str, expected: str, jinja_config: Config) -> None:
    output = formatter(jinja_config, source)

    printer(expected, source, output)
    assert expected == output
