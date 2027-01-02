"""Test for format js.

--format-js
--indent-js

uv run pytest tests/test_config/test_format_js.py
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from djlint.reformat import formatter
from djlint.settings import Config
from tests.conftest import config_builder, printer

if TYPE_CHECKING:
    from pathlib import Path
    from typing import Any

test_data = [
    pytest.param(
        ('<div><script>console.log("hi");</script></div>'),
        ('<div>\n    <script>\n        console.log("hi");\n    </script>\n</div>\n'),
        ({"format_js": True}),
        id="enabled",
    ),
    pytest.param(
        ('<div><script>() => {console.log("hi")}</script></div>'),
        (
            "<div>\n"
            "    <script>\n"
            "     () => {\n"
            '      console.log("hi")\n'
            "     }\n"
            "    </script>\n"
            "</div>\n"
        ),
        ({"format_js": True, "indent_js": 1}),
        id="enabled_with_indent",
    ),
    pytest.param(
        (
            "<div>\n"
            "    <script>\n"
            "        __jsnlog_configure = function(JL) {\n"
            "             JL.setOptions({\n"
            '                  "defaultAjaxUrl": "/analytics/trace"\n'
            "             })\n"
            "        };\n"
            "        try {\n"
            "             __jsnlog_configure(JL);\n"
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
            "        __jsnlog_configure = function(JL) {\n"
            "            JL.setOptions({\n"
            '                "defaultAjaxUrl": "/analytics/trace"\n'
            "            })\n"
            "        };\n"
            "        try {\n"
            "            __jsnlog_configure(JL);\n"
            "        } catch (e) {};\n"
            "    </script>\n"
            "</div>\n"
            "<style>.body {width: 12px}</style>\n"
            "<script src=\"{% static '/js/shared.min.js' %}\"></script>\n"
            "<script src=\"{% static '/js/alive.min.js' %}\"></script>\n"
            "<script src=\"{% static '/js/search.min.js' %}\" defer async></script>\n"
            "<script src=\"{% static '/js/utility.min.js' %}\" defer async></script>\n"
        ),
        ({"format_js": True}),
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
        ({"format_js": True}),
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
        ({"format_js": True}),
        id="ignore",
    ),
    pytest.param(
        (
            '<script type="text/javascript">\n'
            "    let s = `\n"
            "        <p>Text.</p>`;\n"
            "</script>\n"
            "<div>"
            '<script type="text/javascript">\n'
            "    let s = `\n"
            "        <p>Text.\n"
            "      </p>`;\n"
            "</script></div>"
        ),
        (
            "<script>\n"
            "   let s = `\n"
            "        <p>Text.</p>`;\n"
            "</script>\n"
            "<div>\n"
            "    <script>\n"
            "       let s = `\n"
            "        <p>Text.\n"
            "      </p>`;\n"
            "    </script>\n"
            "</div>\n"
        ),
        ({"format_js": True, "indent_js": 3}),
        id="literals",
    ),
    pytest.param(
        (
            "<!-- djlint:off -->\n"
            '  <script id="search-index" type="application/json">{{ search_index }}</script><div></div>\n'
            "  <!-- djlint:on -->"
        ),
        (
            "<!-- djlint:off -->\n"
            '  <script id="search-index" type="application/json">{{ search_index }}</script><div></div>\n'
            "<!-- djlint:on -->\n"
        ),
        ({"format_js": True}),
        id="ignored blocks",
    ),
    pytest.param(
        ("<script>\n{# TODO: fix later #}\nvar x = 1;\n</script>"),
        ("<script>\n    {# TODO: fix later #}\n    var x = 1;\n</script>\n"),
        ({"format_js": True, "profile": "jinja"}),
        id="template comments",
    ),
    pytest.param(
        (
            "<script>\n"
            "{% if x %}\n"
            "a();\n"
            "{% else %}\n"
            'const literal = "__DJLINT_TEMPLATE_TAG_0__";\n'
            "const value = {{ value }};\n"
            "{% endif %}\n"
            "</script>"
        ),
        (
            "<script>\n"
            "    {% if x %}\n"
            "    a();\n"
            "    {% else %}\n"
            '    const literal = "__DJLINT_TEMPLATE_TAG_0__";\n'
            "    const value = {{ value }};\n"
            "    {% endif %}\n"
            "</script>\n"
        ),
        ({"format_js": True, "profile": "jinja"}),
        id="template tags",
    ),
    pytest.param(
        ("<script>\n    function foo() {\n        return 1;\n    }\n\n</script>\n"),
        ("<script>\n    function foo() {\n        return 1;\n    }\n</script>\n"),
        ({"format_js": True}),
        id="no blank line added before the closing tag",
    ),
    pytest.param(
        ('<script type="text/template"><div class="a"><%- x %></div></script>'),
        ('<script type="text/template"><div class="a"><%- x %></div></script>\n'),
        ({"format_js": True}),
        id="a client side template left as written",
    ),
    pytest.param(
        ('<script type="application/ld+json">{"a":1}</script>'),
        ('<script type="application/ld+json">\n    {\n        "a": 1\n    }\n</script>\n'),
        ({"format_js": True}),
        id="json",
    ),
    pytest.param(
        ("<div><span>a</span><script>var t = 1;if (a) {b();}</script></div>"),
        (
            "<div>\n"
            "    <span>a</span><script>\n"
            "        var t = 1;\n"
            "        if (a) {\n"
            "            b();\n"
            "        }\n"
            "    </script>\n"
            "</div>\n"
        ),
        ({"format_js": True}),
        id="indented below the line the tag is on",
    ),
    pytest.param(
        ('<script>var re = new RegExp("<style(.*?)>");</script>\n<style>a{color:red}</style>'),
        (
            "<script>\n"
            '    var re = new RegExp("<style(.*?)>");\n'
            "</script>\n"
            "<style>a{color:red}</style>\n"
        ),
        ({"format_js": True}),
        id="a style tag in a string is javascript",
    ),
    pytest.param(
        ("<!-- <script> -->\n<style>a{color:red}</style>\n<script>x()</script>\n"),
        (
            "<!-- <script> -->\n"
            "<style>\n"
            "    a {\n"
            "        color: red\n"
            "    }\n"
            "</style>\n"
            "<script>\n"
            "    x()\n"
            "</script>\n"
        ),
        ({"format_css": True, "format_js": True}),
        id="a script tag in a comment opens nothing",
    ),
    pytest.param(
        ('<div title="<!--"></div><script>x()</script><!-- -->\n'),
        ('<div title="<!--"></div><script>\n    x()\n</script><!-- -->\n'),
        ({"format_js": True}),
        id="a comment opener in an attribute value opens no comment",
    ),
    pytest.param(
        ("<div>{% block js %}<script>let a=1;</script>{% endblock %}</div>"),
        (
            "<div>\n"
            "    {% block js %}\n"
            "        <script>\n"
            "            let a = 1;\n"
            "        </script>\n"
            "    {% endblock %}\n"
            "</div>\n"
        ),
        ({"format_js": True}),
        id="a template block around a one-line script gets lines of its own",
    ),
    pytest.param(
        ("{% block js %}{{ block.super }}<script>let a=1;</script>{% endblock %}"),
        ("{% block js %}{{ block.super }}<script>\n    let a = 1;\n</script>\n{% endblock %}\n"),
        ({"format_js": True}),
        id="a one-line script after an expression",
    ),
    pytest.param(
        ("<script>f({{{ a }}},1);g()</script>"),
        ("<script>\n    f({{{ a }}}, 1);\n    g()\n</script>\n"),
        ({"format_js": True, "profile": "handlebars"}),
        id="triple braces",
    ),
    pytest.param(
        ("<script>f(1{{ zeros }},1);g()</script>"),
        ("<script>f(1{{ zeros }},1);g()</script>\n"),
        ({"format_js": True}),
        id="a number a template tag ends",
    ),
    pytest.param(
        ("{# keep this <script> last #}\n<div>x</div>\n<script>f()</script>\n"),
        ("{# keep this <script> last #}\n<div>x</div>\n<script>\n    f()\n</script>\n"),
        ({"format_js": True}),
        id="a script tag in a template comment opens nothing",
    ),
    pytest.param(
        ("{# <script>f( )</script> #}\n<script>g()</script>\n"),
        ("{# <script>f( )</script> #}\n<script>\n    g()\n</script>\n"),
        ({"format_js": True, "profile": "django"}),
        id="a script in a template comment left as written",
    ),
    pytest.param(
        (
            '{% comment "note" %}\nthe <script> tag\n{% endcomment %}\n'
            "<p>x</p>\n<script>f()</script>\n"
        ),
        (
            '{% comment "note" %}\nthe <script> tag\n{% endcomment %}\n'
            "<p>x</p>\n<script>\n    f()\n</script>\n"
        ),
        ({"format_js": True}),
        id="a script tag in a comment block opens nothing",
    ),
    pytest.param(
        ("{{!-- a <script> --}}\n{{! a <script> }}\n{{/* a <script> */}}\n<script>f()</script>\n"),
        (
            "{{!-- a <script> --}}\n{{! a <script> }}\n{{/* a <script> */}}\n"
            "<script>\n    f()\n</script>\n"
        ),
        ({"format_js": True}),
        id="a script tag in a handlebars or go comment opens nothing",
    ),
    pytest.param(
        ('<div {# no <script> here #} id="a">x</div>\n<script>f()</script>\n'),
        ('<div {# no <script> here #} id="a">x</div>\n<script>\n    f()\n</script>\n'),
        ({"format_js": True}),
        id="a script tag in a template comment in a tag opens nothing",
    ),
    pytest.param(
        ("<script-x>f( )</script-x>\n<script>f()</script>\n"),
        ("<script-x>\n    f( )\n</script-x>\n<script>\n    f()\n</script>\n"),
        ({"format_js": True}),
        id="a custom element named after a script holds no javascript",
    ),
    pytest.param(
        ('<b title="<script>f( )</script>">x</b>\n<script>f()</script>\n'),
        ('<b title="<script>f( )</script>">x</b>\n<script>\n    f()\n</script>\n'),
        ({"format_js": True}),
        id="a script in an attribute value left as written",
    ),
    pytest.param(
        ('<script>f("{#");</script>\n<script>g("#}");</script>\n'),
        ('<script>\n    f("{#");\n</script>\n<script>\n    g("#}");\n</script>\n'),
        ({"format_js": True, "profile": "html"}),
        id="a template comment opener in a script opens no comment",
    ),
    pytest.param(
        ('<a class="b"">x</a>\n<script>f("a>b");g("<style>")</script>\n<style>a{b:c}</style>\n'),
        (
            '<a class="b"">x</a>\n<script>\n    f("a>b");\n    g("<style>")\n</script>\n'
            "<style>\n    a {\n        b: c\n    }\n</style>\n"
        ),
        ({"format_js": True, "format_css": True}),
        id="a stray quote in a tag hides no script",
    ),
    pytest.param(
        (
            '<a class={% if a %}"b"{% endif %} title="<!--">x</a>\n<script>f( )</script>\n<!-- c -->\n'
        ),
        (
            '<a class={% if a %}"b"{% endif %} title="<!--">x</a>\n'
            "<script>\n    f()\n</script>\n<!-- c -->\n"
        ),
        ({"format_js": True}),
        id="a comment opener in a tag with a stray quote hides no script",
    ),
    pytest.param(
        (
            "{% trans '<a href=\"' %}{{ u }}{% trans '\">x</a>' %}\n"
            '<script>f("a>b");g("<style>")</script>\n<style>a{b:c}</style>\n'
        ),
        (
            "{% trans '<a href=\"' %}{{ u }}{% trans '\">x</a>' %}\n"
            '<script>\n    f("a>b");\n    g("<style>")\n</script>\n'
            "<style>\n    a {\n        b: c\n    }\n</style>\n"
        ),
        ({"format_js": True, "format_css": True}),
        id="a tag begun in a string of a template tag hides no script",
    ),
    pytest.param(
        (
            '<p>Type {{ to start</p>\n<script>g("<style>", {a: {}})</script>\n<style>a{b:c}</style>\n'
        ),
        (
            '<p>Type {{ to start</p>\n<script>\n    g("<style>", {\n        a: {}\n    })\n</script>\n'
            "<style>\n    a {\n        b: c\n    }\n</style>\n"
        ),
        ({"format_js": True, "format_css": True}),
        id="a brace pair in the text hides no script",
    ),
    pytest.param(
        ('<script {% if x %}type="text/x-template"{% endif %}><div><span>hi</span></div></script>'),
        (
            '<script {% if x %}type="text/x-template"{% endif %}><div><span>hi</span></div></script>\n'
        ),
        ({"format_js": True, "profile": "django"}),
        id="a conditional non-code type leaves the script as written",
    ),
    pytest.param(
        (
            '<script {% if x %}type="text/javascript"{% else %}type="text/html"{% endif %}>'
            "<div>hi</div></script>"
        ),
        (
            '<script {% if x %}type="text/javascript"{% else %}type="text/html"{% endif %}>'
            "<div>hi</div></script>\n"
        ),
        ({"format_js": True, "profile": "django"}),
        id="a conditional javascript or html type leaves the script as written",
    ),
    pytest.param(
        ("<script {% if x %}type=text/x-template{% endif %}><div>hi</div></script>"),
        ("<script {% if x %}type=text/x-template{% endif %}><div>hi</div></script>\n"),
        ({"format_js": True, "profile": "django"}),
        id="a conditional unquoted non-code type leaves the script as written",
    ),
    pytest.param(
        ('<script type{% if x %}="text/html"{% endif %}><div>hi</div></script>'),
        ('<script type{% if x %}="text/html"{% endif %}><div>hi</div></script>\n'),
        ({"format_js": True, "profile": "django"}),
        id="a conditional value of the type leaves the script as written",
    ),
    pytest.param(
        ('<script nonce{% if x %}="{{ nonce }}"{% endif %}>var x=1;</script>'),
        ('<script nonce{% if x %}="{{ nonce }}"{% endif %}>\n    var x = 1;\n</script>\n'),
        ({"format_js": True, "profile": "django"}),
        id="a conditional value of another attribute is no type",
    ),
    pytest.param(
        ('<script {% if x %}type="module"{% else %}type="text/babel"{% endif %}>var x=1;</script>'),
        (
            '<script {% if x %}type="module"{% else %}type="text/babel"{% endif %}>\n'
            "    var x = 1;\n"
            "</script>\n"
        ),
        ({"format_js": True, "profile": "django"}),
        id="a script that is code in every branch is formatted",
    ),
    pytest.param(
        ('<script {# type="text/html" #}>var x=1;</script>'),
        ('<script {# type="text/html" #}>\n    var x = 1;\n</script>\n'),
        ({"format_js": True, "profile": "django"}),
        id="a type in a template comment does not hide javascript",
    ),
    pytest.param(
        ("<script><![CDATA[ var a = 1; ]]></script>"),
        ("<script><![CDATA[ var a = 1; ]]></script>\n"),
        ({"format_js": True, "profile": "jinja"}),
        id="a script holding a cdata section is left as written",
    ),
    pytest.param(
        ("<div><script><![CDATA[ var a = 1; ]]></script></div>"),
        ("<div>\n    <script><![CDATA[ var a = 1; ]]></script>\n</div>\n"),
        ({"format_js": True}),
        id="a script holding a cdata section inside an element is left as written",
    ),
    pytest.param(
        ("<script><![CDATA[ var a = 1;</script>"),
        ("<script><![CDATA[ var a = 1;</script>\n"),
        ({"format_js": True}),
        id="an unclosed cdata section in a script is left as written",
    ),
    pytest.param(
        ("<script>\n//<![CDATA[\nvar a=1;\n]]>\n</script>\n"),
        ("<script>\n//<![CDATA[\nvar a=1;\n]]>\n</script>\n"),
        ({"format_js": True}),
        id="a cdata section with a bare closing delimiter in a script is left as written",
    ),
    pytest.param(
        ("<script>{% if x %}<![CDATA[ var a = 1; ]]>{% endif %}</script>"),
        ("<script>{% if x %}<![CDATA[ var a = 1; ]]>{% endif %}</script>\n"),
        ({"format_js": True, "profile": "jinja"}),
        id="a cdata section inside a template block in a script is left as written",
    ),
    pytest.param(
        ("<script>\n//<![CDATA[\nvar a=1;\n//]]>\n</script>\n"),
        ("<script>\n    //<![CDATA[\n    var a = 1;\n    //]]>\n</script>\n"),
        ({"format_js": True}),
        id="a commented cdata section in a script is formatted",
    ),
    pytest.param(
        ("<script>\n/*<![CDATA[*/\nvar a=1;\n/*]]>*/\n</script>\n"),
        ("<script>\n    /*<![CDATA[*/\n    var a = 1;\n    /*]]>*/\n</script>\n"),
        ({"format_js": True}),
        id="a block-commented cdata section in a script is formatted",
    ),
    pytest.param(
        ("<script>\n<!--//--><![CDATA[//><!--\nvar a=1;\n//--><!]]>\n</script>\n"),
        ("<script>\n    <!--//--><![CDATA[//><!--\n    var a = 1;\n    //--><!]]>\n</script>\n"),
        ({"format_js": True}),
        id="an html-commented cdata section in a script is formatted",
    ),
    pytest.param(
        ("<script>\nvar a=1;\n<!--<![CDATA[\nvar b=2;\n//]]>\n</script>\n"),
        ("<script>\nvar a=1;\n<!--<![CDATA[\nvar b=2;\n//]]>\n</script>\n"),
        ({"format_js": True}),
        id="a non-leading html-commented cdata section in a script is left as written",
    ),
    pytest.param(
        ('<script>{# <![CDATA[ #}\nvar s="<![CDATA[a]]>";var a=1;</script>'),
        (
            "<script>\n"
            "    {# <![CDATA[ #}\n"
            '    var s = "<![CDATA[a]]>";\n'
            "    var a = 1;\n"
            "</script>\n"
        ),
        ({"format_js": True, "profile": "jinja"}),
        id="a cdata marker in a string or template comment does not hide javascript",
    ),
    pytest.param(
        ("<script>const s = `a ${`<![CDATA[`}`;var a=1;</script>"),
        ("<script>\n    const s = `a ${`<![CDATA[`}`;\n    var a = 1;\n</script>\n"),
        ({"format_js": True}),
        id="a cdata marker in a nested template literal is formatted",
    ),
    pytest.param(
        ('<script>//<![CDATA[\nvar re=/"/;var a=1;]]></script>'),
        ('<script>//<![CDATA[\nvar re=/"/;var a=1;]]>\n</script>\n'),
        ({"format_js": True}),
        id="a quote in a regex does not hide the end of a cdata section",
    ),
    pytest.param(
        ("<script>var a=b[c[0]]>1;while(a-->0){}</script>"),
        ("<script>\n    var a = b[c[0]] > 1;\n    while (a-- > 0) {}\n</script>\n"),
        ({"format_js": True}),
        id="operators that look like closing delimiters are formatted",
    ),
    pytest.param(
        ("<script>\n<!--\nvar a=1;\n//-->\n</script>\n"),
        ("<script>\n    <!--\n    var a = 1;\n    //-->\n</script>\n"),
        ({"format_js": True}),
        id="a script in an html comment is formatted",
    ),
    pytest.param(
        ("<script>\nvar a=1;\n<!-- old\nvar b=2;\n</script>\n"),
        ("<script>\nvar a=1;\n<!-- old\nvar b=2;\n</script>\n"),
        ({"format_js": True}),
        id="a script with an html comment further down is left as written",
    ),
]


@pytest.mark.parametrize(("source", "expected", "args"), test_data)
def test_base(source: str, expected: str, args: dict[str, Any]) -> None:
    config = config_builder(args)
    output = formatter(config, source)

    printer(expected, source, output)
    assert expected == output
    assert expected == formatter(config, output)


def test_indent_js_keeps_the_other_js_settings(tmp_path: Path) -> None:
    """The option overrides the indent alone, not the whole js block."""
    (tmp_path / ".djlintrc").write_text('{"js": {"wrap_line_length": 80}}', encoding="utf-8")
    template = tmp_path / "a.html"
    template.write_text("<div></div>", encoding="utf-8")

    config = Config(str(template), indent_js=2)

    assert config.js_config == {"wrap_line_length": 80, "indent_size": 2}


def test_brace_style_preserve_inline(tmp_path: Path) -> None:
    """A short object stays on its line under `preserve-inline`."""
    (tmp_path / ".djlintrc").write_text(
        '{"js": {"brace_style": "collapse,preserve-inline"}}', encoding="utf-8"
    )
    template = tmp_path / "a.html"
    template.write_text("<div></div>", encoding="utf-8")
    source = '<script>\n    el.dispatchEvent(new Event("change", { bubbles: true }));\n</script>\n'

    output = formatter(Config(str(template), format_js=True), source)

    printer(source, source, output)
    assert source == output
