"""Test jinja calls written over several lines.

uv run pytest tests/test_jinja/test_multiline_call.py
"""

from __future__ import annotations

import pytest

from djlint.reformat import formatter
from tests.conftest import config_builder, printer

test_data = [
    pytest.param(
        "<div>\n  {{ function(\n    argument='value',\n  ) }}\n</div>\n",
        "<div>\n  {{ function(\n    argument='value',\n  ) }}\n</div>\n",
        id="closing_bracket_keeps_the_indent_of_its_tag",
    ),
    pytest.param(
        "<div>\n  {{ function([\n    nested(\n      argument='value',\n    ),\n  ]) }}\n</div>\n",
        "<div>\n  {{ function([\n    nested(\n      argument='value',\n    ),\n  ]) }}\n</div>\n",
        id="nested_arguments_keep_their_depth",
    ),
    pytest.param(
        "{{ function(\n  argument='value',\n) }}\n",
        "{{ function(\n  argument='value',\n) }}\n",
        id="closing_bracket_at_column_zero",
    ),
    pytest.param(
        "<div>\n  {{ function(\n    a) }}\n</div>\n",
        "<div>\n  {{ function(\n    a) }}\n</div>\n",
        id="closing_bracket_on_the_argument_line",
    ),
    pytest.param(
        "<div>\n  {{\n    function('a',\n      b=1)\n  }}\n</div>\n",
        "<div>\n  {{\n    function('a',\n      b=1)\n  }}\n</div>\n",
        id="a_call_on_the_line_after_its_opening_braces_stays_there",
    ),
    pytest.param(
        "<nav>\n{{\npagination({\n'a': x,\n'b': y\n})\n}}\n</nav>\n",
        "<nav>\n  {{\n    pagination({\n      'a': x,\n      'b': y\n    })\n  }}\n</nav>\n",
        id="a_dict_passed_to_a_call_on_its_own_line_keeps_its_depth",
    ),
    pytest.param(
        "<div>\n{{\nfunction({'a': [1, 2]})\n}}\n</div>\n",
        "<div>\n  {{\n    function({'a': [1, 2]})\n  }}\n</div>\n",
        id="data_passed_to_a_call_on_its_own_line_is_still_formatted",
    ),
    pytest.param(
        "<p>\n  {{ function(\n    a=\"<a id='x' href='{}' class='cccccccccccccccccccccccccccccccccccccccccccccc'>x</a>\",\n"
        "    b=1) }}\n</p>\n",
        "<p>\n  {{ function(\n    a=\"<a id='x' href='{}' class='cccccccccccccccccccccccccccccccccccccccccccccc'>x</a>\",\n"
        "    b=1) }}\n</p>\n",
        id="markup_in_a_string_of_a_call_across_lines_keeps_its_attributes",
    ),
    pytest.param(
        "<div>{{ function(a, b) }}</div>\n",
        "<div>{{ function(a, b) }}</div>\n",
        id="a_call_on_one_line_is_left_alone",
    ),
    pytest.param(
        "{{ func(title={'text': 'hello'},\nitems=[\n{\n'type': 'test'\n}\n]) }}\n",
        "{{ func(title={'text': 'hello'},\n"
        "  items=[\n"
        "    {\n"
        "      'type': 'test'\n"
        "    }\n"
        "  ]) }}\n",
        id="nested_array_close_with_paren_is_indented",
    ),
    pytest.param(
        "{{ func(title={'text': 'hello'},\ndata={\n'key': 'value'\n}) }}\n",
        "{{ func(title={'text': 'hello'},\n  data={\n    'key': 'value'\n  }) }}\n",
        id="nested_dict_close_with_paren_is_indented",
    ),
    pytest.param(
        "{{ func(\nouter={\n'inner': {\n'key': 'value'\n}}) }}\n",
        "{{ func(\n  outer={\n    'inner': {\n      'key': 'value'\n    }}) }}\n",
        id="double_nested_dict_close_not_confused_with_template_close",
    ),
    pytest.param(
        "{{ func(\n  outer={\n    'inner': {\n      'key': value\n    }}) -}}\n",
        "{{ func(\n  outer={\n    'inner': {\n      'key': value\n    }}) -}}\n",
        id="whitespace_control_close_after_nested_dicts_keeps_indent",
    ),
    pytest.param(
        "{{ func(\n  outer={\n    'inner': {\n      'key': value\n    }}) | safe }}\n",
        "{{ func(\n  outer={\n    'inner': {\n      'key': value\n    }}) | safe }}\n",
        id="filter_after_nested_dicts_keeps_indent",
    ),
    pytest.param(
        "<div>\n  {{\n    function(\n      nested(\n        'a'\n      ))\n  }}) text\n</div>\n",
        "<div>\n  {{\n    function(\n      nested(\n        'a'\n      ))\n  }}) text\n</div>\n",
        id="literal_parenthesis_after_template_close_keeps_tag_indent",
    ),
    pytest.param(
        "{% if f(\nitems=[\n1\n]) %}\nx\n{% endif %}\n",
        "{% if f(\n  items=[\n    1\n  ]) %}\n  x\n{% endif %}\n",
        id="nested_array_close_before_block_tag_close_is_indented",
    ),
    pytest.param(
        "{{ function([\nnested(\nargument=value),\n]) }}\n",
        "{{ function([\n  nested(\n    argument=value),\n]) }}\n",
        id="close_of_a_bracket_opened_on_the_tag_line_keeps_tag_indent",
    ),
    pytest.param(
        "{{ outer(\ninner(\na\n)) }}\n",
        "{{ outer(\n  inner(\n    a\n  )) }}\n",
        id="nested_call_close_is_indented",
    ),
    pytest.param(
        '{{ f("a",\n["b",\n"c"],\n"d",\n"e") }}\n',
        '{{ f("a",\n  ["b",\n    "c"],\n  "d",\n  "e") }}\n',
        id="argument_after_a_list_closed_after_its_last_item_goes_back_a_level",
    ),
    pytest.param(
        "{{ f(a,\ng(b,\nc),\nd,\ne) }}\n",
        "{{ f(a,\n  g(b,\n    c),\n  d,\n  e) }}\n",
        id="argument_after_a_call_closed_after_its_last_argument_goes_back_a_level",
    ),
    pytest.param(
        '{% if a %}{{ f(\n  x,\n  y="b<br>c"\n) }}{% endif %}\n<p>d</p>\n',
        '{% if a %}{{ f(\n  x,\n  y="b<br>c"\n) }}{% endif %}\n<p>d</p>\n',
        id="markup_in_a_string_stays_there_after_a_block_tag",
    ),
    pytest.param(
        '{% block a %}b{% endblock %}{% call f({\n"c": "<div>d</div>e<hr>"\n}) %}g{% endcall %}\n',
        '{% block a %}b{% endblock %}{% call f({\n"c": "<div>d</div>e<hr>"\n}) %}g{% endcall %}\n',
        id="markup_in_a_string_of_a_call_block_stays_there_after_a_block_tag",
    ),
    pytest.param(
        '{% if a %}{{ f(\n  x,\n  y="{% if b %}c{% endif %}"\n) }}{% endif %}\n<p>d</p>\n',
        '{% if a %}{{ f(\n  x,\n  y="{% if b %}c{% endif %}"\n) }}{% endif %}\n<p>d</p>\n',
        id="a_block_tag_in_a_string_stays_there_after_a_block_tag",
    ),
]


@pytest.mark.parametrize(("source", "expected"), test_data)
def test_multiline_call(source: str, expected: str) -> None:
    config = config_builder({"profile": "jinja", "indent": 2, "quote_style": "single"})

    output = formatter(config, source)

    printer(expected, source, output)
    assert output == expected
    assert formatter(config, output) == output


@pytest.mark.parametrize("after", ["{# c #}", "<b>c</b>", "<!-- c -->", "{# c #}<b>d</b>"])
@pytest.mark.parametrize(
    "tag", ["{{ f(\n        a,\n        b) }}", "{% set x = [\n        a,\n        b] %}"]
)
def test_what_follows_a_tag_over_several_lines_keeps_its_level(tag: str, after: str) -> None:
    source = f"<div>\n    {tag}{after}\n    <p>e</p>\n</div>\n"
    config = config_builder({"profile": "jinja"})

    output = formatter(config, source)

    printer(source, source, output)
    assert output == source


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        pytest.param(
            '<div><p>a {{ f([{"key": "a long enough value"}]) }} b</p></div>\n',
            "<div>\n"
            "  <p>\n"
            "    a {{ f([\n"
            "      {\n"
            '        "key": "a long enough value"\n'
            "      }\n"
            "    ]) }} b\n"
            "  </p>\n"
            "</div>\n",
            id="call",
        ),
        pytest.param(
            '<p>{% set x = [{"key": "a long enough value"}] %}</p>\n',
            '<p>\n  {% set x = [\n    {\n      "key": "a long enough value"\n    }\n  ] %}\n</p>\n',
            id="set",
        ),
    ],
)
def test_a_tag_spread_amid_a_line_is_laid_out_at_once(source: str, expected: str) -> None:
    config = config_builder({"profile": "jinja", "indent": 2, "max_line_length": 40})

    output = formatter(config, source)

    printer(expected, source, output)
    assert output == expected
    assert formatter(config, output) == output
