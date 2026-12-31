"""Test golang block indentation.

uv run pytest tests/test_golang/test_blocks.py
"""

from __future__ import annotations

import pytest

from djlint.reformat import formatter
from tests.conftest import config_builder, printer

test_data = [
    pytest.param(
        ('{{ define "main" }}\n{{ if .Page }}\n{{ .Page.Title }}\n{{ end }}\n{{ end }}\n'),
        (
            '{{ define "main" }}\n'
            "    {{ if .Page }}\n"
            "        {{ .Page.Title }}\n"
            "    {{ end }}\n"
            "{{ end }}\n"
        ),
        id="issue 734 define if blocks indent (issue 734)",
    ),
    pytest.param(
        ("{{ range .Items }}\n<li>{{ .Name }}</li>\n{{ end }}\n<p>after</p>\n"),
        ("{{ range .Items }}\n    <li>{{ .Name }}</li>\n{{ end }}\n<p>after</p>\n"),
        id="range_block",
    ),
    pytest.param(
        ("{{ if .A }}\n<p>a</p>\n{{ else if .B }}\n<p>b</p>\n{{ else }}\n<p>c</p>\n{{ end }}\n"),
        (
            "{{ if .A }}\n    <p>a</p>\n{{ else if .B }}\n    <p>b</p>\n"
            "{{ else }}\n    <p>c</p>\n{{ end }}\n"
        ),
        id="else_and_else_if_branches",
    ),
    pytest.param(
        (
            "{{ with .User }}\n{{ .Name }}\n{{ end }}\n"
            '{{ block "sidebar" . }}\n<p>x</p>\n{{ end }}\n'
        ),
        (
            "{{ with .User }}\n    {{ .Name }}\n{{ end }}\n"
            '{{ block "sidebar" . }}\n    <p>x</p>\n{{ end }}\n'
        ),
        id="with_and_block_pairs",
    ),
    pytest.param(
        (
            "{{ if .Ok }}yes{{ end }}\n<p>after</p>\n"
            "{{ with .User }}{{ .Name }}{{ end }}\n<p>tail</p>\n"
        ),
        (
            "{{ if .Ok }}yes{{ end }}\n<p>after</p>\n"
            "{{ with .User }}{{ .Name }}{{ end }}\n<p>tail</p>\n"
        ),
        id="single_line_pairs_do_not_leak_indent",
    ),
    pytest.param(
        ("{{- if .Page }}\n<p>x</p>\n{{- end }}\n"),
        ("{{- if .Page }}\n    <p>x</p>\n{{- end }}\n"),
        id="whitespace_control_blocks",
    ),
    pytest.param(
        ('{{ template "footer" . }}\n{{ .Title }}\n{{ .end }}\n{{ ends }}\n'),
        ('{{ template "footer" . }}\n{{ .Title }}\n{{ .end }}\n{{ ends }}\n'),
        id="single_tags_and_end_lookalikes_untouched",
    ),
    pytest.param(
        (
            "{{ with .U }}\n{{ if .A }}\n<p>a</p>\n{{ end }}{{ if .B }}\n"
            "<p>b</p>\n{{ end }}\n{{ end }}\n"
        ),
        (
            "{{ with .U }}\n    {{ if .A }}\n        <p>a</p>\n"
            "    {{ end }}{{ if .B }}\n        <p>b</p>\n    {{ end }}\n"
            "{{ end }}\n"
        ),
        id="glued_end_and_opener_keep_stack_in_sync",
    ),
    pytest.param(
        (
            "{{ with .U }}\n{{ if .A }}\n<p>a</p>\n"
            '{{ end }}{{ if eq .B "{{" }}\n<p>b</p>\n{{ end }}\n{{ end }}\n'
        ),
        (
            "{{ with .U }}\n    {{ if .A }}\n        <p>a</p>\n"
            '    {{ end }}{{ if eq .B "{{" }}\n        <p>b</p>\n    {{ end }}\n'
            "{{ end }}\n"
        ),
        id="glued_opener_with_braces_in_a_string",
    ),
    pytest.param(
        (
            "{{ with .U }}\n{{ if .A }}\n<p>a</p>\n"
            "{{ end }}{# {{ if .B }} #}\n<p>b</p>\n{{ end }}\n{{ end }}\n"
        ),
        (
            "{{ with .U }}\n    {{ if .A }}\n        <p>a</p>\n"
            "    {{ end }}{# {{ if .B }} #}\n        <p>b</p>\n    {{ end }}\n"
            "{{ end }}\n"
        ),
        id="glued_opener_between_braces_that_open_no_comment",
    ),
    pytest.param(
        ("{{ if .A }}\n{{/* note */}}\n<p>a</p>\n{{ end }}\n"),
        ("{{ if .A }}\n    {{/* note */}}\n    <p>a</p>\n{{ end }}\n"),
        id='a comment is not a block close, despite starting with "{{/"',
    ),
    pytest.param(
        ("<div>\n{{-\n/* note */ -}}\n<p>a</p>\n</div>\n"),
        ("<div>\n    {{- /* note */ -}}\n    <p>a</p>\n</div>\n"),
        id="a_comment_on_the_line_after_its_braces_joins_them",
    ),
    pytest.param(
        ("{{-\n\n    /* <div>\n  note */}}\n<p>a</p>\n"),
        ("{{- /* <div>\n  note */}}\n<p>a</p>\n"),
        id="an_indented_comment_over_several_lines_joins_its_braces",
    ),
    pytest.param(
        ("<pre>\n{{-\n/* note */ -}}\n</pre>\n<!--\n{{-\n/* note */ -}}\n-->\n"),
        ("<pre>\n{{-\n/* note */ -}}\n</pre>\n<!--\n{{-\n/* note */ -}}\n-->\n"),
        id="a_comment_in_a_block_that_is_left_alone_stays",
    ),
    pytest.param(
        ('{{- "{{-\n/* a */" -}}\n{{-\n$x := 1 -}}\n'),
        ('{{- "{{-\n/* a */" -}}\n{{-\n    $x := 1 -}}\n'),
        id="a_string_and_a_statement_on_the_next_line_stay",
    ),
    pytest.param(
        ("<!-- {% raw %} -->\n{{-\n/* note */ -}}\n"),
        ("<!-- {% raw %} -->\n{{- /* note */ -}}\n"),
        id="a_raw_tag_that_nothing_closes_hides_no_comment_after_it",
    ),
    pytest.param(
        ("<!-- {% raw %} -->\n{{-\n/* note */ -}}\n<!-- {% endraw %} -->\n"),
        ("<!-- {% raw %} -->\n{{- /* note */ -}}\n<!-- {% endraw %} -->\n"),
        id="raw_tags_in_html_comments_hide_no_comment_between_them",
    ),
]


@pytest.mark.parametrize(("source", "expected"), test_data)
def test_formatter(source: str, expected: str) -> None:
    output = formatter(config_builder({"profile": "golang"}), source)

    printer(expected, source, output)
    assert expected == output


@pytest.mark.parametrize(("profile", "block"), [("jinja", "raw"), ("django", "verbatim")])
def test_text_that_looks_like_a_comment_stays_in_a_raw_block(profile: str, block: str) -> None:
    source = f'<div title="{{% {block} %}}{{{{-\n/* note */ -}}}}{{% end{block} %}}"></div>\n'
    output = formatter(config_builder({"profile": profile}), source)

    printer(source, source, output)
    assert source == output


@pytest.mark.parametrize(
    "source",
    [
        pytest.param(
            '<div title="{% raw %}{{-\n/* note */ -}}<!--\n{% raw %}\n-->{% endraw %}">\n    </div>\n',
            id="opener_inside",
        ),
        pytest.param(
            '<div title="{% raw %}{% endraw %\n{{-\n/* note */ -}}{% endraw %}"></div>\n',
            id="incomplete_closing_tag_inside",
        ),
    ],
)
def test_a_raw_block_goes_on_to_its_first_closing_tag(source: str) -> None:
    output = formatter(config_builder({"profile": "jinja"}), source)

    printer(source, source, output)
    assert source == output
