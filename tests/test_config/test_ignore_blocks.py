"""Test for ignored blocks.

--ignore-blocks 'raw'

uv run pytest tests/test_config/test_ignore_blocks.py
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
        ("{% raw%}   {%endraw %}"),
        ("{% raw %}   {% endraw %}\n"),
        ({"ignore_blocks": "raw"}),
        id="ignore_raw",
    ),
    pytest.param(
        ("{% raw%} <div><img/></div>  {%endraw %}"),
        ("{% raw %}\n<div>\n    <img />\n</div>\n{% endraw %}\n"),
        ({"ignore_blocks": "raw"}),
        id="ignore_raw_with_html_inside",
    ),
    pytest.param(
        ("{% raw%}<div></div>{%endraw %}"),
        ("{% raw %}\n    <div></div>\n{% endraw %}\n"),
        ({"ignore_blocks": "junk"}),
        id="dont_ignore_raw",
    ),
    pytest.param(
        "{% #card %}\n<div>\n<p>text</p>\n</div>\n{% /card %}\n",
        "{% #card %}\n<div>\n    <p>text</p>\n</div>\n{% /card %}\n",
        ({"ignore_blocks": "#card", "custom_blocks": "#card"}),
        id="ignore_slippers_component",
    ),
    pytest.param(
        ("{% raws%}<div></div>{%endraws %}"),
        ("{% raws %}\n    <div></div>\n{% endraws %}\n"),
        ({"ignore_blocks": "raw", "custom_blocks": "raws"}),
        id="test overlap",
    ),
    pytest.param(
        ("<p>\n{% raw %}\ntest\n{% endraw %}\n</p>"),
        ("<p>\n    {% raw %}\n    test\n    {% endraw %}\n</p>\n"),
        ({"ignore_blocks": "raw"}),
        id="ignore_raw_indented",
    ),
    pytest.param(
        ("<section>\n{% example %}\n<p>test</p>\n{% endexample %}\n</section>"),
        ("<section>\n    {% example %}\n    <p>test</p>\n    {% endexample %}\n</section>\n"),
        ({"ignore_blocks": "example"}),
        id="ignore_custom_block_indented",
    ),
    pytest.param(
        ("<p>\n{% raw %}\ntest\n{% endraw %}\n</p>"),
        ("<p>\n    {% raw %}\n    test\n    {% endraw %}\n</p>\n"),
        ({"ignore_blocks": "raw,"}),
        id="blank_entries_are_dropped",
    ),
]


@pytest.mark.parametrize(("source", "expected", "args"), test_data)
def test_base(source: str, expected: str, args: dict[str, Any]) -> None:
    output = formatter(config_builder(args), source)

    printer(expected, source, output)
    assert expected == output
