"""Test liquid profile.

uv run pytest tests/test_liquid/test_liquid.py
"""

from __future__ import annotations

import pytest

from djlint.reformat import formatter
from djlint.settings import Config
from tests.conftest import config_builder, lint_printer, linter, printer

test_data = [
    pytest.param(
        (
            "{% case product.type %}\n"
            '{% when "shirt" %}\n'
            "<p>shirt</p>\n"
            '{% when "pants" %}\n'
            "<p>pants</p>\n"
            "{% else %}\n"
            "<p>other</p>\n"
            "{% endcase %}\n"
        ),
        (
            "{% case product.type %}\n"
            '{% when "shirt" %}\n'
            "    <p>shirt</p>\n"
            '{% when "pants" %}\n'
            "    <p>pants</p>\n"
            "{% else %}\n"
            "    <p>other</p>\n"
            "{% endcase %}\n"
        ),
        id="case_when_branches",
    ),
    pytest.param(
        ("{% capture note %}\n<span>hi</span>\n{% endcapture %}\n{% assign x = 1 %}\n"),
        ("{% capture note %}\n    <span>hi</span>\n{% endcapture %}\n{% assign x = 1 %}\n"),
        id="capture_block_assign_single",
    ),
    pytest.param(
        (
            "{% unless sold_out %}\n<button>buy</button>\n{% elsif backorder %}\n"
            "<p>soon</p>\n{% endunless %}\n"
        ),
        (
            "{% unless sold_out %}\n    <button>buy</button>\n{% elsif backorder %}\n"
            "    <p>soon</p>\n{% endunless %}\n"
        ),
        id="unless_elsif",
    ),
    pytest.param(
        (
            "{% tablerow product in collection.products cols:2 %}\n"
            "{{ product.title }}\n"
            "{% endtablerow %}\n"
        ),
        (
            "{% tablerow product in collection.products cols:2 %}\n"
            "    {{ product.title }}\n"
            "{% endtablerow %}\n"
        ),
        id="tablerow_block",
    ),
    pytest.param(
        (
            "{% schema %}\n"
            '{ "name": "x",   "settings": [] }\n'
            "{% endschema %}\n"
            "{% style %}\n"
            ".a  {color:red}\n"
            "{% endstyle %}\n"
        ),
        (
            "{% schema %}\n"
            '{ "name": "x",   "settings": [] }\n'
            "{% endschema %}\n"
            "{% style %}\n"
            ".a  {color:red}\n"
            "{% endstyle %}\n"
        ),
        id="shopify_section_bodies_untouched",
    ),
    pytest.param(
        ("{% comment %}note{% endcomment %}\n{%- if a -%}\n<p>x</p>\n{%- endif -%}\n"),
        ("{% comment %}note{% endcomment %}\n{%- if a -%}\n    <p>x</p>\n{%- endif -%}\n"),
        id="comment_block_and_whitespace_control",
    ),
    pytest.param(
        ("{% capture t %}{{ a }}{% endcapture %}\n<p>after</p>\n"),
        ("{% capture t %}{{ a }}{% endcapture %}\n<p>after</p>\n"),
        id="single_line_capture_does_not_leak_indent",
    ),
    pytest.param(
        (
            '{% form "cart", cart %}\n<button>go</button>\n{% endform %}\n'
            "{% paginate items by 12 %}\n<p>x</p>\n{% endpaginate %}\n"
        ),
        (
            '{% form "cart", cart %}\n    <button>go</button>\n{% endform %}\n'
            "{% paginate items by 12 %}\n    <p>x</p>\n{% endpaginate %}\n"
        ),
        id="form_and_paginate_blocks",
    ),
    pytest.param(
        ('<div>\n    {% schema %}\n{ "a": 1,\n  "b": 2 }\n{% endschema %}\n</div>\n'),
        ('<div>\n    {% schema %}\n{ "a": 1,\n  "b": 2 }\n{% endschema %}\n</div>\n'),
        id="nested_schema_idempotent_and_untouched",
    ),
    pytest.param(
        (
            "<div>\n"
            "    {% highlight python linenos %}\n"
            "def f():\n"
            "    if a:\n"
            "        return   1\n"
            "\n\n\n"
            "x = '<DIV class=\"b   a\"><br/></DIV>'\n"
            "{% endhighlight %}\n"
            "<p>a</p>\n"
            "</div>\n"
        ),
        (
            "<div>\n"
            "    {% highlight python linenos %}\n"
            "def f():\n"
            "    if a:\n"
            "        return   1\n"
            "\n\n\n"
            "x = '<DIV class=\"b   a\"><br/></DIV>'\n"
            "{% endhighlight %}\n"
            "    <p>a</p>\n"
            "</div>\n"
        ),
        id="highlighted_code_untouched",
    ),
    pytest.param(
        "<p>{%- highlight ruby -%}  a   b {%- endhighlight -%}</p>\n",
        "<p>{%- highlight ruby -%}  a   b {%- endhighlight -%}</p>\n",
        id="highlighted_code_on_one_line_untouched",
    ),
]


@pytest.mark.parametrize(("source", "expected"), test_data)
def test_formatter(source: str, expected: str) -> None:
    output = formatter(config_builder({"profile": "liquid"}), source)

    printer(expected, source, output)
    assert expected == output


def test_profile_defaults() -> None:
    config = Config("dummy/source.html", profile="liquid")

    names = {x["rule"]["name"] for x in config.linter_rules}
    assert "D004" not in names
    assert "J004" not in names
    assert "J018" not in names
    assert "H005" in names
    assert "T038" in names


@pytest.mark.parametrize(
    "code",
    [
        "\n<IMG src=a>\n<script>\n",
        "\n<IMG src=a>\n<!--\n",
        "\n<script>var x={a:1};</script>\n",
        "<style>.a{color:red}</style>",
        "\n<!-- djlint:off -->\n<IMG src=a>\n",
        "",
    ],
)
def test_highlighted_code_is_any_text(code: str) -> None:
    source = f"{{% highlight html %}}{code}{{% endhighlight %}}\n<script>\n    real();\n</script>\n"
    config = config_builder({"profile": "liquid", "format_js": True, "format_css": True})

    output = formatter(config, source)

    printer(source, source, output)
    assert source == output


def test_highlighted_code_in_a_script() -> None:
    """The lines around the code are indented with the script, the code is not."""
    source = (
        "<script>\n/* {% highlight html %}\n<b>\n  x\n{% endhighlight %} */\nvar a=1;\n</script>\n"
    )
    expected = (
        "<script>\n    /* {% highlight html %}\n<b>\n  x\n{% endhighlight %} */\n"
        "    var a = 1;\n</script>\n"
    )
    config = config_builder({"profile": "liquid", "format_js": True})

    output = formatter(config, source)

    printer(expected, source, output)
    assert expected == output


def test_highlighted_code_is_not_linted() -> None:
    source = (
        "{% highlight html %}\n<IMG src=a>\n\n\n\n{{x}}\n<script>\n{% endhighlight %}\n"
        "<script>\n    real();\n</script>\n"
    )

    result = linter(config_builder({"profile": "liquid"}), source, "test.html", "test.html")

    lint_printer(source, [], result["test.html"])
    assert not result["test.html"]


@pytest.mark.parametrize(
    "text",
    [
        "{% raw %}{% highlight html %}{% endraw %}",
        "{% raw %}\n{% highlight html %}\n{% endraw %}",
        "{% raw %}{% highlight html %}{% raw %}{% endraw %}",
        "{% raw %}{% highlight html %}{% endhighlight %}{% endraw %}",
        "{% comment %}{% highlight html %}{% endcomment %}",
        "{% # {% highlight html %}",
        '{{ "{% highlight html %}" }}',
    ],
)
def test_highlight_tag_that_is_text(text: str) -> None:
    source = f"{text}\n<IMG src=a>\n{{% highlight html %}}<IMG src=b>{{% endhighlight %}}\n"
    config = config_builder({"profile": "liquid"})

    output = formatter(config, source)

    assert '<img src="a">' in output
    assert "{% highlight html %}<IMG src=b>{% endhighlight %}" in output

    result = linter(config, source, "test.html", "test.html")
    line = text.count("\n") + 2
    assert [x["line"] for x in result["test.html"] if x["code"] == "H009"] == [f"{line}:1"]
    assert not [x for x in result["test.html"] if x["code"] == "T038"]


def test_highlight_block_in_a_raw_block() -> None:
    source = "{% raw %}{% highlight html %}<IMG src=a>{% endhighlight %}{% endraw %}\n"

    output = formatter(config_builder({"profile": "liquid"}), source)

    assert '<img src="a">' in output


def test_highlight_without_an_end_tag_in_other_profiles() -> None:
    """The tag of the same name in Haystack stands alone."""
    source = "{% highlight result.text with query %}\n<div>\n<p>a</p>\n</div>\n"
    expected = "{% highlight result.text with query %}\n<div>\n    <p>a</p>\n</div>\n"

    output = formatter(config_builder({"profile": "django"}), source)

    printer(expected, source, output)
    assert expected == output


def test_liquid_tags_do_not_leak_into_other_profiles() -> None:
    """The djangosnippets switch/case idiom uses {% case %} as a single tag."""
    source = "<div>\n    {% case foo %}\n    <span>a</span>\n</div>\n"
    django = config_builder({"profile": "django"})

    output = formatter(django, source)
    printer(source, source, output)
    assert output == source

    result = linter(django, source, "test.html", "test.html")
    lint_printer(source, [], result["test.html"])
    assert not [x for x in result["test.html"] if x["code"] == "T038"]
