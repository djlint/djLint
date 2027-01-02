"""Formatting a file twice must give the same result as formatting it once.

uv run pytest tests/test_idempotency.py
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from djlint.reformat import formatter
from tests.conftest import config_builder, printer

if TYPE_CHECKING:
    from typing import Any

templates = [
    pytest.param(
        "{% if x %}\n    {#\n        line\n    #}\n{% endif %}\n", id="multiline template comment"
    ),
    pytest.param(
        "<div>\n    {% set p = {\n        a: 1\n    } %}\n</div>\n", id="multiline set block"
    ),
    pytest.param(
        '<svg viewBox="0 0 24 24">\n    <path d="\n    {% block p %}\n'
        '    {% endblock p %}\n    " />\n</svg>\n',
        id="template tag inside an attribute value",
    ),
    pytest.param(
        (
            "<!DOCTYPE html>\n"
            '<html lang="en">\n'
            "    <head></head>\n"
            "    <body>\n"
            "        <script>\n"
            "            function foo() {\n"
            "                return \\`\n"
            "                    <div>\n"
            "                        <p>Text</p>\n"
            "                    </div>\n"
            "                \\`;\n"
            "            }\n"
            "        </script>\n"
            "    </body>\n"
            "</html>\n"
        ),
        id="script with an escaped backtick",
    ),
    pytest.param(
        "<style>\n    .a {\n        color: red;\n    }\n\n</style>\n",
        id="style with a trailing blank line",
    ),
    pytest.param(
        '<a href = "http://example.test/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa">T</a>\n',
        id="long attribute with space around equals",
    ),
    pytest.param(
        "<pre>\n  keep   this\n</pre>\n<textarea>\n  and this\n</textarea>\n", id="verbatim blocks"
    ),
    pytest.param(
        "{% for x in y %}\n    <li>{{ x }}</li>\n{% endfor %}\n", id="template block with html"
    ),
    pytest.param('<div class="a  b"\n     id="c">\n    text\n</div>\n', id="multiline attributes"),
    pytest.param(
        "<!-- djlint:off -->\n   left   alone\n<!-- djlint:on -->\n<div>x</div>\n",
        id="djlint off block",
    ),
    pytest.param(
        "{{ with .U }}\n{{ if .A }}\n<p>a</p>\n{{ end }}\n{{ end }}\n", id="golang block tags"
    ),
    pytest.param(
        "{% set hero %}{% block h %}{% endblock %}{% endset %}\n", id="single line set block"
    ),
    pytest.param(
        "{{ function(\n    a=1,\n    b=2,\n) }}\n", id="call arguments on their own lines"
    ),
    pytest.param(
        "<p>\n    {% language 'de' %}text{% endlanguage %}\n    <span>x</span>\n</p>\n",
        id="single line template block among siblings",
    ),
    pytest.param("<script>-</script>v\n", id="text right after a script element"),
    pytest.param(
        "{% block js %}{{ block.super }}<script>f();\ng();</script>{% endblock %}\n",
        id="script closed on its last line in a template block",
    ),
    pytest.param(
        '<div><p>a</p><script>var a = "{% x %}"</script><p>b</p></div>\n',
        id="template delimiters inside javascript",
    ),
    pytest.param('<input id="ab"  type="cdef">\n', id="extra space between attributes"),
    pytest.param(
        '<li><code>{%-</code></li>\n<h2 id="a" tabindex="-1" class="title is-2">x</h2>\n<li><code>-%}</code></li>\n',
        id="template delimiter written as prose",
    ),
    pytest.param(
        '<td>{% x }%?</td>\n<h2 id="a" tabindex="-1" class="title is-2">x</h2>\n<p><code>{% tag %}</code></p>\n',
        id="unclosed template tag before a heading",
    ),
    pytest.param(
        "    <pre><code>a\n      b</code></pre>\n\n<p>x</p>\n",
        id="indented verbatim block above a blank line",
    ),
    pytest.param(
        "{% if a %}y{% endif %}<p>\ntext\n</p>\nz\n",
        id="template block closed on the line it opens",
    ),
    pytest.param(
        '<a class="a b">text<style>a{color:red}</style><hr></a>\n',
        id="element opened before a style block",
    ),
    pytest.param(
        '<figure>&amp;<small class="a b"> text </small></figure>\n',
        id="text opening a line before an inline element",
    ),
    pytest.param(
        "<div><b>y<style>a{color:red}</style>z</b></div>\n",
        id="markup after a style closer on the same line",
    ),
    pytest.param(
        "<div hidden><pre>  keep  </pre><script>var a = 1</script><br></div>\n",
        id="inline pre before a script on one line",
    ),
    pytest.param(
        "<div>\n<div>\n<div>\n"
        '<a class="btn btn-primary" href="{{ url_for(\'org.new\') }}">\n'
        "{{ _('Create a new organization now, then add data') }}\n</a>\n</div>\n</div>\n</div>\n",
        id="element whose content fits on its line only without the indentation",
    ),
    pytest.param(
        "<script type=text/javascript>\nvar a = 1\n</script>\n", id="unquoted default type"
    ),
    pytest.param(
        "<nav>\n  {{\n    pagination({\n      'a': { 'c': 'x' },\n      'b': y\n    })\n  }}\n</nav>\n",
        id="call on the line after its opening braces",
    ),
    pytest.param(
        "<link rel=\"a\"\n      href=\"/c?f={{\n        t | r(' ', '+') +\n        c\n"
        '      }}&d=f" />\n',
        id="template tag across lines in an attribute value",
    ),
    pytest.param(
        '<div>\n{% set x = "a\n   b" %}\n{{ f("c\n  d") }}\n</div>\n',
        id="string across lines in a template tag",
    ),
    pytest.param(
        '{% raw %}{{ "a\n   b" }}{% endraw %}\n<pre>{{ "c\n  d" }}</pre>\n'
        '<!-- djlint:off -->\n{% set x = "e\n f" %}\n<!-- djlint:on -->\n'
        '<script>var a = {{ "g\n  h" }};</script>\n',
        id="string across lines in a template tag left as written",
    ),
    pytest.param(
        '<div title=\'{{ "a\n   b" }}\' x-data="{ a: \'{{ "c\n  d" }}\', b: 1, c: 2 }"'
        " srcset='{{ \"e\n f\" }} 1x, b 2x' class='{{ \"g\n h\" }}'>x</div>\n",
        id="string across lines in a template tag in attribute values",
    ),
    pytest.param(
        "<script type=text/javascript {{- s }}></script>\n<form method=POST {{- s }}></form>\n"
        "<style type=text/javascript></style>\n<link type=text/css rel=icon>\n"
        "<script type=text/javascript/></script>\n",
        id="types and methods left alone or dropped",
    ),
    pytest.param(
        '<div>\n{% trans "a %}\n   b" %}\n</div>\n', id="string across lines holding a closer"
    ),
    pytest.param(
        '<div class="aaaaaaaaaaaaaaaaaaaa" id="bbbbbbbbbbbbbbbbbbbb" {# note #}>t</div>\n'
        "<p {# note #}>t</p>\n",
        id="template comment ending the attributes",
    ),
    pytest.param(
        "<a class=x {{- s }} href=/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaa id=bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb>"
        "t</a>\n<a class={{ c -}} x>t</a>\n<a class=x {#- c #}y>t</a>\n",
        id="bare value beside a trimming template tag",
    ),
    pytest.param(
        '<div{% if a %} hidden{% endif %} class="aaaaaaaaaaaaaaaaaaaaaaaaaaaa"{{ s }}'
        ' id="bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"{# c #}>t</div>\n',
        id="template tags written against the tag name or an attribute",
    ),
    pytest.param(
        '<script src="https://cdn.example.com/some/long/path/to/a/library/file.min.js"'
        ' integrity="sha384-abcdefghijklmnop" crossorigin="anonymous">var a = 1; b();</script>\n'
        '<style media="screen and (min-width: 900px)" data-a="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"'
        ' data-b="bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb">a{color:red}b{color:blue}</style>\n',
        id="long script and style tags with a body",
    ),
    pytest.param(
        '<html><head><noscript><meta a="b" /></noscript><script>var t = 1;if (a) {b();}</script>'
        "</head></html>\n<div><span>a</span><script>var t = 1;if (a) {b();}</script></div>\n",
        id="script on the line of other markup",
    ),
    pytest.param(
        "<script>\nx({\n  a: search.get('hang')\n    ? { urlParams: { hang: '1' } }\n"
        "    : undefined,\n});\n</script>\n",
        id="ternary written over lines",
    ),
    pytest.param(
        '<script>var re = new RegExp("<style(.*?)>(.*?)<\\/style>");</script>\n'
        "<style>a{color:red}</style>\n",
        id="style tag written in a javascript string",
    ),
    pytest.param(
        '<script type="text/template"><div class="a"><%- x %></div></script>\n',
        id="script holding a client side template",
    ),
    pytest.param(
        '<p><input value="{{ _("a students\' b") }}"></p>\n<p>x</p>\n',
        id="the attribute's own quote in a template string inside it",
    ),
    pytest.param(
        '<button class="control" aria-disabled="false" "="" title="Adjust video volume">'
        '<button class="control quality-control is-hidden" aria-disabled="false" title="HD">\n',
        id="a stray quote in a tag",
    ),
    pytest.param(
        '<div data-x="{{ "a  =  b" }}" class="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa">x</div>\n'
        '<div class="x  {{ "a  b" }}">x</div>\n<div style="a: 1;\n  b: {{ "c\n  d" }}">x</div>\n'
        '<div style="color: red; content: {{ x|default("a;b") }}" class="aaaaaaaaaaaaaaaaaaaaaa">'
        "x</div>\n"
        '<img srcset="{{ f("a 1x, b") }} 2x, c.png 3x" class="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa">\n'
        '<script type="text/javascript" src={{url}} data-x="{{ "a > b" }}"></script>\n',
        id="template tags in attribute values",
    ),
]

option_sets = [
    pytest.param({}, id="defaults"),
    pytest.param({"preserve_leading_space": True}, id="preserve-leading-space"),
    pytest.param({"preserve_blank_lines": True}, id="preserve-blank-lines"),
    pytest.param({"single_attribute_per_line": True}, id="single-attribute-per-line"),
    pytest.param({"format_css": True, "format_js": True}, id="format-css-js"),
    pytest.param(
        {"blank_line_after_tag": "load", "blank_line_before_tag": "block"}, id="blank-line-tags"
    ),
    pytest.param({"max_attribute_length": 20}, id="max-attribute-length"),
    pytest.param({"indent": 2}, id="indent-2"),
    pytest.param(
        {"profile": "golang", "preserve_leading_space": True}, id="golang-preserve-leading-space"
    ),
    pytest.param(
        {"profile": "jinja", "format_attribute_js_json": True, "preserve_class_newlines": True},
        id="jinja-format-attribute-js-json",
    ),
]


profile_templates = [
    pytest.param(
        "django",
        "<li><strong>{% blocktranslate trimmed %}a b{% endblocktranslate %}</strong></li>\n",
        id="trimmed translation in an inline element",
    ),
    pytest.param(
        "django",
        '<p><em>{% if a %}{% trans "b" %} {% endif %}<a href="?">{% trans "c" %}</a></em></p>\n',
        id="template block in an inline element",
    ),
    pytest.param(
        "django",
        '<button type="button">{% icon "a" %}{% block b %}{% endblock %}</button>\n',
        id="empty block after a tag in a button",
    ),
    pytest.param(
        "handlebars",
        "{{!-- it's --}}\n<p>a</p>\n{{!-- it's --}}\n",
        id="html between apostrophes in handlebars comments",
    ),
    pytest.param(
        "handlebars",
        "{{! it's }}\n<p>a</p>\n{{! it's }}\n",
        id="html between apostrophes in short handlebars comments",
    ),
    pytest.param(
        "golang",
        "{{/* it's */}}\n<p>a</p>\n{{/* it's */}}\n",
        id="html between apostrophes in golang comments",
    ),
    pytest.param(
        "handlebars",
        '{{#if a}}\n<button type="button" {{#if b}} c {{else}} d {{/if}}>\n  {{ e }}\n</button>\n{{/if}}\n',
        id="else among the attributes of a tag",
    ),
    pytest.param("handlebars", "{{'<div>{{'}}\n", id="tags in a string"),
    pytest.param("jinja", "<div>\n{{ '<p>{{ x }}</p>' }}\n</div>\n", id="output tag in a string"),
    pytest.param(
        "jinja",
        "<div>\n{% if a %}{{ f(\n1\n) }}\ntext\n{% endif %}\n</div>\n",
        id="a call joined after a block tag",
    ),
    pytest.param(
        "jinja",
        "<div>\n{% if a %}{% set x = [\n1\n] %}\ntext\n{% endif %}\n</div>\n",
        id="a set joined after a block tag",
    ),
    pytest.param(
        "jinja",
        "<div>\n{% if a %} {{ f(\n1\n) }}<p>\n{{ f(\n1\n) }} </p> {% endif %} b\n</div>\n",
        id="calls joined in an element and beside it",
    ),
]


@pytest.mark.parametrize(("profile", "source"), profile_templates)
def test_formatting_is_a_fixed_point_with_a_profile(profile: str, source: str) -> None:
    config = config_builder({"profile": profile})
    once = formatter(config, source)
    twice = formatter(config, once)

    printer(once, source, twice)
    assert once == twice


@pytest.mark.parametrize("args", option_sets)
@pytest.mark.parametrize("source", templates)
def test_formatting_is_a_fixed_point(source: str, args: dict[str, Any]) -> None:
    config = config_builder(args)
    once = formatter(config, source)
    twice = formatter(config, once)

    printer(once, source, twice)
    assert once == twice
    # The markers holding line breaks during formatting never reach the output.
    assert "\x00" not in once
