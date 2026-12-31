"""Test for custom blocks.

--custom-blocks 'toc'

uv run pytest tests/test_config/test_custom_blocks.py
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
            "{% example stuff %}<p>this is a very very long paragraph that does nothing except be a long paragraph asdfasdfasdfasdfasdf fasdf asdfasdfasdf</p>{% endexample %}\n"
            "\n"
            "{% verylongexampletagthatiskindaneattolookat stuff%}{{ tag }}{% endverylongexampletagthatiskindaneattolookat %}"
        ),
        (
            "{% example stuff %}<p>this is a very very long paragraph that does nothing except be a long paragraph asdfasdfasdfasdfasdf fasdf asdfasdfasdf</p>{% endexample %}\n"
            "{% verylongexampletagthatiskindaneattolookat stuff %}{{ tag }}{% endverylongexampletagthatiskindaneattolookat %}\n"
        ),
        ({"custom_blocks": "toc,example,verylongexampletagthatiskindaneattolookat"}),
        id="one",
    ),
    pytest.param(
        (
            "{% custom_block %}\n"
            "    {% custom_block_but_different %}\n"
            "    <p>some other content</p>\n"
            "{% endcustom_block %}\n"
        ),
        (
            "{% custom_block %}\n"
            "    {% custom_block_but_different %}\n"
            "    <p>some other content</p>\n"
            "{% endcustom_block %}\n"
        ),
        ({"custom_blocks": "custom_block"}),
        id="custom_block_with_similar_tag",
    ),
    pytest.param(
        (
            "<div>\n"
            "    {% trans %}\n"
            "        <p>content</p>\n"
            "    {% endtrans %}\n"
            "    <p>after</p>\n"
            "</div>\n"
        ),
        (
            "<div>\n"
            "    {% trans %}\n"
            "        <p>content</p>\n"
            "    {% endtrans %}\n"
            "    <p>after</p>\n"
            "</div>\n"
        ),
        ({"custom_blocks": "trans", "profile": "jinja"}),
        id="trans_as_custom_block_still_unindents",
    ),
    pytest.param(
        (
            "{% story default with {\n"
            "    name: 'Footer',\n"
            "    parameters: {\n"
            "        docs: {\n"
            "            story: 'A footer.',\n"
            "        },\n"
            "    },\n"
            "} %}\n"
            "    {% include 'footer.html.twig' with {\n"
            "        page: page,\n"
            "        has_footer: true,\n"
            "    } %}\n"
            "{% endstory %}\n"
        ),
        (
            "{% story default with {\n"
            "    name: 'Footer',\n"
            "    parameters: {\n"
            "        docs: {\n"
            "            story: 'A footer.',\n"
            "        },\n"
            "    },\n"
            "} %}\n"
            '    {% include "footer.html.twig" with {\n'
            "        page: page,\n"
            "        has_footer: true,\n"
            "    } %}\n"
            "{% endstory %}\n"
        ),
        ({"custom_blocks": "story", "profile": "nunjucks"}),
        id="issue 1040 multiline tag params keep indent (issue 1040)",
    ),
    pytest.param(
        ('{% component "calendar" date="2015-06-19" / %}\n<div>\n    <p>hello</p>\n</div>\n'),
        ('{% component "calendar" date="2015-06-19" / %}\n<div>\n    <p>hello</p>\n</div>\n'),
        ({"custom_blocks": "component,slot,fill"}),
        id="issue 1113 self closing tag does not indent (issue 1113)",
    ),
    pytest.param(
        (
            '{% component "card" %}\n'
            '    {% slot "icon" url="/static/icon.svg" / %}\n'
            "    <p>text</p>\n"
            "{% endcomponent %}\n"
        ),
        (
            '{% component "card" %}\n'
            '    {% slot "icon" url="/static/icon.svg" / %}\n'
            "    <p>text</p>\n"
            "{% endcomponent %}\n"
        ),
        ({"custom_blocks": "component,slot,fill"}),
        id="issue 1113 self closing tag inside block (issue 1113)",
    ),
    pytest.param(
        (
            "{% component %}\n"
            "    {% slot %}\n"
            "    <p>text</p>\n"
            "    {% endslot %}\n"
            "{% endcomponent %}\n"
        ),
        (
            "{% component %}\n"
            "    {% slot %}\n"
            "        <p>text</p>\n"
            "    {% endslot %}\n"
            "{% endcomponent %}\n"
        ),
        ({"custom_blocks": "component, ,slot,"}),
        id="blank_entries_are_dropped",
    ),
    pytest.param(
        (
            "<div>\n"
            '{% #Card title="x" %}\n'
            "{% Button %}\n"
            '{% #Button type="a" %}Go{% /Button %}\n'
            "{%- #Button -%}\n"
            "<p>text</p>\n"
            "{%- /Button -%}\n"
            "{% /Card %}\n"
            "<p>after</p>\n"
            "</div>\n"
        ),
        (
            "<div>\n"
            '    {% #Card title="x" %}\n'
            "        {% Button %}\n"
            '        {% #Button type="a" %}Go{% /Button %}\n'
            "        {%- #Button -%}\n"
            "            <p>text</p>\n"
            "        {%- /Button -%}\n"
            "    {% /Card %}\n"
            "    <p>after</p>\n"
            "</div>\n"
        ),
        ({"custom_blocks": "#Card,#Button", "profile": "django"}),
        id="hash_blocks",
    ),
    pytest.param(
        '{% #card %}<a class="{% #card %}y{% /card %}">c</a>\n<p>text</p>\n{% /card %}\n',
        '{% #card %}<a class="{% #card %}y{% /card %}">c</a>\n    <p>text</p>\n{% /card %}\n',
        ({"custom_blocks": "#card", "profile": "django"}),
        id="hash_block_on_the_line_of_another",
    ),
    pytest.param(
        "{% #card %}\n{% #card-footer %}\n<p>text</p>\n{% /card-footer %}\n{% /card %}\n",
        "{% #card %}\n    {% #card-footer %}\n    <p>text</p>\n    {% /card-footer %}\n{% /card %}\n",
        ({"custom_blocks": "#card", "profile": "django"}),
        id="hash_block_of_a_longer_name",
    ),
    pytest.param(
        "{% #card %}\n<p>text</p>\n{% /card %}\n{% /nav %}\n<p>after</p>\n",
        "{% #card %}\n    <p>text</p>\n{% /card %}\n{% /nav %}\n<p>after</p>\n",
        ({"custom_blocks": "#card", "profile": "django"}),
        id="hash_block_not_in_the_option",
    ),
]


@pytest.mark.parametrize(("source", "expected", "args"), test_data)
def test_base(source: str, expected: str, args: dict[str, Any]) -> None:
    output = formatter(config_builder(args), source)

    printer(expected, source, output)
    assert expected == output
