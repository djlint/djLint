"""Test for format css.

--format-css
--indent-css

uv run pytest tests/test_config/test_format_css.py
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
        ("<div><style>body{color:red}</style></div>"),
        (
            "<div>\n"
            "    <style>\n"
            "        body {\n"
            "            color: red\n"
            "        }\n"
            "    </style>\n"
            "</div>\n"
        ),
        ({"format_css": True}),
        id="enabled",
    ),
    pytest.param(
        ("<div><style>body{color:red}</style></div>"),
        ("<div>\n    <style>\n     body {\n      color: red\n     }\n    </style>\n</div>\n"),
        ({"format_css": True, "indent_css": 1}),
        id="enabled_with_indent",
    ),
    pytest.param(
        (
            "<div>\n"
            "    <script>\n"
            "          __jsnlog_configure = function(JL) {\n"
            "               JL.setOptions({\n"
            '                    "defaultAjaxUrl": "/analytics/trace"\n'
            "             })\n"
            "        };\n"
            "        try {\n"
            "              __jsnlog_configure(JL);\n"
            "        } catch (e) {};\n"
            "    </script>\n"
            "</div>\n"
            "<style>.body {width: 12px}\n"
            "</style>\n"
            "<script src=\"{% static '/js/shared.min.js' %}\"></script>\n"
            "<script src=\"{% static '/js/alive.min.js' %}\"></script>\n"
            "<script src=\"{% static '/js/search.min.js' %}\" defer async></script>\n"
            "<script src=\"{% static '/js/utility.min.js' %}\" defer async></script>"
        ),
        (
            "<div>\n"
            "    <script>\n"
            "          __jsnlog_configure = function(JL) {\n"
            "               JL.setOptions({\n"
            '                    "defaultAjaxUrl": "/analytics/trace"\n'
            "             })\n"
            "        };\n"
            "        try {\n"
            "              __jsnlog_configure(JL);\n"
            "        } catch (e) {};\n"
            "    </script>\n"
            "</div>\n"
            "<style>\n"
            "    .body {\n"
            "        width: 12px\n"
            "    }\n"
            "</style>\n"
            "<script src=\"{% static '/js/shared.min.js' %}\"></script>\n"
            "<script src=\"{% static '/js/alive.min.js' %}\"></script>\n"
            "<script src=\"{% static '/js/search.min.js' %}\" defer async></script>\n"
            "<script src=\"{% static '/js/utility.min.js' %}\" defer async></script>\n"
        ),
        ({"format_css": True}),
        id="enabled_block_one",
    ),
    pytest.param(
        (
            "<html>\n"
            "    <head>\n"
            "        <style>\n"
            "            body {}\n"
            "\n"
            "            div {}\n"
            "        </style>\n"
            "    </head>\n"
            "    <script>\n"
            "        let a;\n"
            "\n"
            "        let b;\n"
            "    </script>\n"
            "</html>"
        ),
        (
            "<html>\n"
            "    <head>\n"
            "        <style>\n"
            "            body {}\n"
            "\n"
            "            div {}\n"
            "        </style>\n"
            "    </head>\n"
            "    <script>\n"
            "        let a;\n"
            "\n"
            "        let b;\n"
            "    </script>\n"
            "</html>\n"
        ),
        ({"format_css": True}),
        id="blank lines",
    ),
    pytest.param(
        (
            "<script>\n"
            "    /* beautify preserve:start */\n"
            "function(){}\n"
            "    function(){}\n"
            "        function(){}\n"
            "\n"
            "    /* beautify preserve:end */\n"
            "</script>\n"
            "<script>\n"
            "    /* beautify ignore:start */\n"
            "function(){}\n"
            "    function(){}\n"
            "        function(){}\n"
            "\n"
            "    /* beautify ignore:end */\n"
            "</script>\n"
            "<style>\n"
            "    /* beautify ignore:start */\n"
            "                            .class {display: none;}\n"
            "    /* beautify ignore:end */\n"
            "</style>"
        ),
        (
            "<script>\n"
            "    /* beautify preserve:start */\n"
            "function(){}\n"
            "    function(){}\n"
            "        function(){}\n"
            "\n"
            "    /* beautify preserve:end */\n"
            "</script>\n"
            "<script>\n"
            "    /* beautify ignore:start */\n"
            "function(){}\n"
            "    function(){}\n"
            "        function(){}\n"
            "\n"
            "    /* beautify ignore:end */\n"
            "</script>\n"
            "<style>\n"
            "    /* beautify ignore:start */\n"
            "                            .class {display: none;}\n"
            "    /* beautify ignore:end */\n"
            "</style>\n"
        ),
        ({"format_css": True}),
        id="ignore",
    ),
    pytest.param(
        (
            "<!-- djlint:off -->\n"
            "  <style> body{color:{{ search_index }};}</style><div></div>\n"
            "  <!-- djlint:on -->"
        ),
        (
            "<!-- djlint:off -->\n"
            "  <style> body{color:{{ search_index }};}</style><div></div>\n"
            "<!-- djlint:on -->\n"
        ),
        ({"format_js": True}),
        id="ignored blocks",
    ),
    pytest.param(
        ("<style>\n{# TODO: fix later #}\nbody{color:red;}\n</style>"),
        ("<style>\n    {# TODO: fix later #}\n    body {\n        color: red;\n    }\n</style>\n"),
        ({"format_css": True, "profile": "jinja"}),
        id="template comments",
    ),
    pytest.param(
        (
            "<style>\n"
            "{% if x %}\n"
            "body{color:{{ color }};}\n"
            "{% else %}\n"
            "body{color:blue;}\n"
            "{% endif %}\n"
            "</style>"
        ),
        (
            "<style>\n"
            "    {% if x %}\n"
            "    body {\n"
            "        color: {{ color }};\n"
            "    }\n"
            "    {% else %}\n"
            "    body {\n"
            "        color: blue;\n"
            "    }\n"
            "    {% endif %}\n"
            "</style>\n"
        ),
        ({"format_css": True, "profile": "jinja"}),
        id="template tags",
    ),
    pytest.param(
        ("{% if a %}<style>a{color:red}</style>{% endif %}"),
        (
            "{% if a %}\n"
            "    <style>\n"
            "        a {\n"
            "            color: red\n"
            "        }\n"
            "    </style>\n"
            "{% endif %}\n"
        ),
        ({"format_css": True}),
        id="a template block around a one-line style gets lines of its own",
    ),
    pytest.param(
        ("{# the <style> below is inlined #}\n<style>a{color:red}</style>\n"),
        (
            "{# the <style> below is inlined #}\n"
            "<style>\n"
            "    a {\n"
            "        color: red\n"
            "    }\n"
            "</style>\n"
        ),
        ({"format_css": True}),
        id="a style tag in a template comment opens nothing",
    ),
    pytest.param(
        ("<style><![CDATA[ .a > b { color: red } ]]></style>"),
        ("<style><![CDATA[ .a > b { color: red } ]]></style>\n"),
        ({"format_css": True, "profile": "jinja"}),
        id="a style holding a cdata section is left as written",
    ),
    pytest.param(
        ("<div><style><![CDATA[ .a > b { color: red } ]]></style></div>"),
        ("<div>\n    <style><![CDATA[ .a > b { color: red } ]]></style>\n</div>\n"),
        ({"format_css": True}),
        id="a style holding a cdata section inside an element is left as written",
    ),
    pytest.param(
        ("<style><!--<![CDATA[\n.a>b{color:red}\n]]>--></style>"),
        ("<style><!--<![CDATA[\n.a>b{color:red}\n]]>-->\n</style>\n"),
        ({"format_css": True}),
        id="a style holding an html-comment-prefixed cdata section is left as written",
    ),
    pytest.param(
        ("<style>\n/*<![CDATA[*/\n.a>b{color:red}\n]]>\n</style>\n"),
        (
            "<style>\n"
            "    /*<![CDATA[*/\n"
            "    .a>b {\n"
            "        color: red\n"
            "    }\n"
            "\n"
            "    ]]>\n"
            "</style>\n"
        ),
        ({"format_css": True}),
        id="a cdata section with a bare closing delimiter in a style is formatted",
    ),
    pytest.param(
        ("<style>\n<!--\n.a{color:red}\n-->\n</style>\n"),
        ("<style>\n<!--\n.a{color:red}\n-->\n</style>\n"),
        ({"format_css": True}),
        id="a style in an html comment is left as written",
    ),
    pytest.param(
        ("<style>\n/*<![CDATA[*/\n.a>b{color:red}\n/*]]>*/\n</style>\n"),
        (
            "<style>\n"
            "    /*<![CDATA[*/\n"
            "    .a>b {\n"
            "        color: red\n"
            "    }\n"
            "\n"
            "    /*]]>*/\n"
            "</style>\n"
        ),
        ({"format_css": True}),
        id="a block-commented cdata section in a style is formatted",
    ),
    pytest.param(
        ('<style>{# <![CDATA[ #}\n.a::before{content:"<![CDATA[x]]>"}</style>'),
        (
            "<style>\n"
            "    {# <![CDATA[ #}\n"
            "    .a::before {\n"
            '        content: "<![CDATA[x]]>"\n'
            "    }\n"
            "</style>\n"
        ),
        ({"format_css": True, "profile": "jinja"}),
        id="a cdata marker in a string or template comment does not hide css",
    ),
]


@pytest.mark.parametrize(("source", "expected", "args"), test_data)
def test_base(source: str, expected: str, args: dict[str, Any]) -> None:
    config = config_builder(args)
    output = formatter(config, source)

    printer(expected, source, output)
    assert expected == output
    assert expected == formatter(config, output)
