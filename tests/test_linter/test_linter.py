# ruff: noqa: N802
"""Djlint linter rule tests.

uv run pytest tests/test_linter/test_linter.py
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from djlint._cli import main as djlint  # noqa: PLC2701
from djlint.output import build_stats_output
from tests.conftest import write_to_file

if TYPE_CHECKING:
    from tempfile import _TemporaryFileWrapper

    from click.testing import CliRunner

    from djlint.settings import Config
    from djlint.types import LintError


def test_H011(runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes]) -> None:
    write_to_file(tmp_file.name, b"<div class=test></div>")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert result.exit_code == 1
    assert "H011 1:" in result.output

    write_to_file(tmp_file.name, b" {{ func( id=html_id,) }}")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert result.exit_code == 0
    assert "H011 1:" not in result.output

    write_to_file(
        tmp_file.name, b'<meta name="viewport" content="width=device-width, initial-scale=1">'
    )
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H011 1:" not in result.output

    write_to_file(
        tmp_file.name,
        b"<a href=\"{{ url_for('connection_bp.one_connection', connection_id=connection.id) }}\">{{ connection }}</a>",
    )
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H011 1:" not in result.output


def test_H012(runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes]) -> None:
    write_to_file(tmp_file.name, b'<div class = "stuff">')
    result = runner.invoke(djlint, (tmp_file.name,))
    assert result.exit_code == 1
    assert "H012 1:" in result.output

    write_to_file(tmp_file.name, b"<h3>#= title #</h3>")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert result.exit_code == 0
    assert "H012 1:" not in result.output

    write_to_file(
        tmp_file.name,
        b"<p>{% if activity.reporting_groups|length <= 0 %}<h3>{% trans 'General' %}</h3>{% endif %}</p>",
    )
    result = runner.invoke(djlint, (tmp_file.name,))
    print(result.output)
    assert result.exit_code == 0
    assert "H012 1:" not in result.output

    write_to_file(
        tmp_file.name,
        b"""<button x-on:click="myVariable = {{ myObj.id }}" class="text-red-600 hover:text-red-800">
<span x-text="showSource == true ? 'Hide source' : 'Show source'"></span>
<button x-on:click="open = !open" class="flex items-center mt-2">""",
    )
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H012" not in result.output


def test_H013(runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes]) -> None:
    write_to_file(tmp_file.name, b'<img height="12" width="12"/>')
    result = runner.invoke(djlint, (tmp_file.name,))
    assert result.exit_code == 1
    assert "H013 1:" in result.output
    print(result.output)
    assert "found 1 error" in result.output

    write_to_file(tmp_file.name, b'<img src="a" data-alt="b"/>')
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H013 1:" in result.output

    write_to_file(tmp_file.name, b'<img src="a" title="alt=x"/>')
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H013 1:" in result.output

    write_to_file(tmp_file.name, b'<img src="a" alt="b"/>')
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H013" not in result.output

    write_to_file(tmp_file.name, b'<img src="a" alt = "b"/>')
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H013" not in result.output


def test_H014(runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes]) -> None:
    write_to_file(tmp_file.name, b"</div>\n\n\n<p>")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert result.exit_code == 1
    assert "H014 2:" in result.output

    write_to_file(tmp_file.name, b"</div>\n\n   \n<p>")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H014 2:" in result.output

    write_to_file(tmp_file.name, b"</div>\n\n<p>")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H014" not in result.output

    write_to_file(tmp_file.name, b"</div>\n\n\n<p>")
    result = runner.invoke(djlint, (tmp_file.name, "--max-blank-lines", "2"))
    assert "H014" not in result.output

    result = runner.invoke(djlint, (tmp_file.name, "--preserve-blank-lines"))
    assert "H014" not in result.output

    write_to_file(tmp_file.name, b"<!-- djlint:off -->\n</div>\n\n\n<p>\n<!-- djlint:on -->")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H014" not in result.output


def test_H015(runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes]) -> None:
    write_to_file(tmp_file.name, b"</h1><p>")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert result.exit_code == 1
    assert "H015 1:" in result.output

    # any line counts, not only the last one
    write_to_file(tmp_file.name, b"<h1>a</h1> <p>b</p>\n<p>c</p>\n")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H015 1:" in result.output

    # the next tag is on a line of its own
    write_to_file(tmp_file.name, b"<h1>a</h1>\n<p>b</p>")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H015" not in result.output

    # a closing tag is not the next element
    write_to_file(tmp_file.name, b"<div><h1>a</h1></div><p>b</p>\n")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H015" not in result.output


def test_H016(runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes]) -> None:
    write_to_file(tmp_file.name, b"<html>\nstuff\n</html>")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert result.exit_code == 1
    assert "H016 1:" in result.output

    write_to_file(tmp_file.name, b"<html>\n<title>stuff</title>\n</html>")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H016" not in result.output

    write_to_file(
        tmp_file.name,
        b"""\
        <html>
        <title id="title-reload-with-htmx" data-foo="bar">stuff</title>
        </html>""",
    )
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H016" not in result.output


def test_H017(runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes]) -> None:
    write_to_file(tmp_file.name, b"<img this >")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H017 1:" not in result.output

    write_to_file(tmp_file.name, b"<img this >")
    result = runner.invoke(djlint, (tmp_file.name, "--include", "H017"))
    assert result.exit_code == 1
    assert "H017 1:" in result.output

    result = runner.invoke(djlint, (tmp_file.name, "--include", "H017,H018"))
    assert "H017 and H018 enforce opposite void tag styles" in result.output

    result = runner.invoke(djlint, (tmp_file.name, "--include", "H017"))
    assert "conflicts" not in result.output

    write_to_file(tmp_file.name, b"<keygen><command><menuitem>")
    result = runner.invoke(djlint, (tmp_file.name, "--include", "H017"))
    assert "H017" not in result.output

    write_to_file(tmp_file.name, b"<keygen/><command/><menuitem/>")
    result = runner.invoke(djlint, (tmp_file.name, "--include", "H018"))
    assert "H018" not in result.output

    write_to_file(tmp_file.name, b"<br>")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H017 1:" not in result.output

    write_to_file(tmp_file.name, b"<br>")
    result = runner.invoke(djlint, (tmp_file.name, "--include", "H017"))
    assert result.exit_code == 1
    assert "H017 1:" in result.output

    write_to_file(tmp_file.name, b"<br >")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H017 1:" not in result.output

    write_to_file(tmp_file.name, b"<br >")
    result = runner.invoke(djlint, (tmp_file.name, "--include", "H017"))
    assert result.exit_code == 1
    assert "H017 1:" in result.output

    write_to_file(tmp_file.name, b'<meta charset="utf-8">')
    result = runner.invoke(djlint, (tmp_file.name, "--include", "H017"))
    assert result.exit_code == 1
    assert "H017 1:" in result.output

    write_to_file(tmp_file.name, b"<colgroup><colgroup asdf></colgroup></colgroup>")
    result = runner.invoke(djlint, (tmp_file.name, "--include", "H017"))
    print(result.output)
    assert "H017 1:" not in result.output

    write_to_file(tmp_file.name, b"<image {{ > }} />")
    result = runner.invoke(djlint, (tmp_file.name, "--include", "H017"))
    assert "H017" not in result.output


def test_H018(runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes]) -> None:
    write_to_file(tmp_file.name, b"<img this />")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H018 1:" not in result.output

    write_to_file(tmp_file.name, b"<img this />")
    result = runner.invoke(djlint, (tmp_file.name, "--include", "H018"))
    assert result.exit_code == 1
    assert "H018 1:" in result.output

    write_to_file(tmp_file.name, b"<br/>")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H018 1:" not in result.output

    write_to_file(tmp_file.name, b"<br/>")
    result = runner.invoke(djlint, (tmp_file.name, "--include", "H018"))
    assert result.exit_code == 1
    assert "H018 1:" in result.output

    write_to_file(tmp_file.name, b"<br />")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H018 1:" not in result.output

    write_to_file(tmp_file.name, b"<br />")
    result = runner.invoke(djlint, (tmp_file.name, "--include", "H018"))
    assert result.exit_code == 1
    assert "H018 1:" in result.output

    write_to_file(tmp_file.name, b'<meta charset="utf-8" />')
    result = runner.invoke(djlint, (tmp_file.name, "--include", "H018"))
    assert result.exit_code == 1
    assert "H018 1:" in result.output

    write_to_file(tmp_file.name, b'<svg><path d="M0 0" /></svg>')
    result = runner.invoke(djlint, (tmp_file.name, "--include", "H018"))
    assert "H018" not in result.output

    write_to_file(tmp_file.name, b"<colgroup><colgroup asdf></colgroup></colgroup>")
    result = runner.invoke(djlint, (tmp_file.name, "--include", "H018"))
    print(result.output)
    assert "H018 1:" not in result.output

    write_to_file(tmp_file.name, b"<image {{ /> }} >")
    result = runner.invoke(djlint, (tmp_file.name, "--include", "H018"))
    assert "H018" not in result.output

    # --close-void-tags writes the slash, so the formatter's own output is
    # never rejected
    write_to_file(tmp_file.name, b"<br />")
    result = runner.invoke(djlint, (tmp_file.name, "--include", "H018", "--close-void-tags"))
    assert result.exit_code == 0
    assert "H018" not in result.output


def test_DJ018(runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes]) -> None:
    write_to_file(
        tmp_file.name,
        b'<a href="/Collections?handler=RemoveAgreement&id=@a.Id">\n<form action="/Collections"></form></a>',
    )

    write_to_file(
        tmp_file.name,
        b'<a href="#">\n<form action="#"><a href="#tab">\n<form action="#go"></form></a></form></a>',
    )
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "D018" not in result.output


def test_H019(runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes]) -> None:
    write_to_file(tmp_file.name, b"<a href='javascript:abc()'>asdf</a>")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert result.exit_code == 1
    assert "H019 1:" in result.output

    write_to_file(tmp_file.name, b"<form action='javascript:abc()'></form>")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert result.exit_code == 1
    assert "H019 1:" in result.output


def test_H020(runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes]) -> None:
    write_to_file(tmp_file.name, b"<div></div>")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert result.exit_code == 1
    assert "H020 1:" in result.output

    write_to_file(tmp_file.name, b"<span>\n   </span>")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert result.exit_code == 1
    assert "H020 1:" in result.output

    # whitespace before the closing bracket of the end tag
    write_to_file(tmp_file.name, b"<div></div\n>")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert result.exit_code == 1
    assert "H020 1:" in result.output

    write_to_file(tmp_file.name, b"<td></td>")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert result.exit_code == 0
    assert "H020" not in result.output

    write_to_file(tmp_file.name, b"<slot></slot>")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert result.exit_code == 0
    assert "H020" not in result.output


def test_H022(runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes]) -> None:
    write_to_file(tmp_file.name, b'<a href="http://">')
    result = runner.invoke(djlint, (tmp_file.name,))
    assert result.exit_code == 1
    assert "H022 1:" in result.output


@pytest.mark.parametrize(
    "reported",
    [
        b"&mdash;",
        b"&aacute;",
        b"&#63;",
        b"&#x3F;",
        b"&#063;",
        b"&copy;",
        b"&Commat;",
        b"&NBSP;",
        b"&tab;",
        b"&Lt;",
        b"&CounterClockwiseContourIntegral;",
        b'<a href=" &#63; "></a>',
    ],
)
def test_H023(runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes], reported: bytes) -> None:
    write_to_file(tmp_file.name, reported)
    result = runner.invoke(djlint, (tmp_file.name,))
    assert result.exit_code == 1
    assert "H023 1:" in result.output


@pytest.mark.parametrize(
    "quiet",
    [
        b"&gt;",
        b"&amp;",
        b"&apos;",
        b"&shy;",
        b"&nbsp;",
        b"&zwnj;",
        b"&zwj;",
        b"&lrm;",
        b"&hairsp;",
        b"&lbrace;",
        b"&rbrace;",
        b"&lcub;",
        b"&#123;",
        b"&#x7D;",
        b"&percnt;",
        b"&num;",
        b"&dollar;",
        b"&commat;",
        b"&#64;",
        b"&#x40;",
        b"&#37;",
        b"&#x24;",
        b"&#039;",
        b"&#x0022;",
        b"&#10;",
        b"&#x20;",
        b"&NewLine;",
        b"&#x202E;",
        b"&#8203;",
        b"&#x200c;",
        b"&#160;",
        b"&#xfeff;",
        b'<a href=" foo & bar; "></a>',
    ],
)
def test_H023_quiet(
    runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes], quiet: bytes
) -> None:
    write_to_file(tmp_file.name, quiet)
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H023" not in result.output


def test_H024(runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes]) -> None:
    write_to_file(tmp_file.name, b'<script type="hare">')
    result = runner.invoke(djlint, (tmp_file.name,))
    assert result.exit_code == 1
    assert "H024" not in result.output

    write_to_file(tmp_file.name, b'<script type="text/javascript">')
    result = runner.invoke(djlint, (tmp_file.name,))
    assert result.exit_code == 1
    assert "H024" in result.output

    write_to_file(tmp_file.name, b'<style type="text/css">')
    result = runner.invoke(djlint, (tmp_file.name,))
    assert result.exit_code == 1
    assert "H024" in result.output


def test_H025(runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes]) -> None:
    write_to_file(tmp_file.name, b"<div>")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert result.exit_code == 1
    assert "H025 1:" in result.output

    write_to_file(tmp_file.name, b"<!-- comment -->")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert result.exit_code == 0
    assert "H025" not in result.output

    write_to_file(tmp_file.name, b"<!DOCTYPE html>")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert result.exit_code == 0
    assert "H025" not in result.output

    write_to_file(tmp_file.name, b"<link {% url_for('something') %} />")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert result.exit_code == 0
    assert "H025" not in result.output

    write_to_file(tmp_file.name, b"<br>")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H025" not in result.output

    write_to_file(tmp_file.name, b"<alpha />")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H025" not in result.output

    write_to_file(tmp_file.name, b"<alpha>\n</alpha>")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H025" not in result.output

    write_to_file(
        tmp_file.name,
        b'<script src="{% static \'notifications/notify.js\' %}" type="text/javascript"></script>',
    )
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H025" not in result.output

    write_to_file(
        tmp_file.name,
        b'<script src="{% static "folder/foo.js" %}?version={% some_version %}"></script>',
    )
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H025" not in result.output

    write_to_file(tmp_file.name, b"<script />")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H025" not in result.output

    write_to_file(tmp_file.name, b"<tr ><td>Foo</td></tr>")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H025" not in result.output

    write_to_file(tmp_file.name, b"<p>Foo\n<p>Foo</p>")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H025 1:" in result.output
    assert "H025 2:" not in result.output

    write_to_file(
        tmp_file.name,
        b"""<p>Here comes a paragraph
<ul>
    <li>First Item</li>
</ul>
</p>""",
    )
    result = runner.invoke(djlint, (tmp_file.name,))
    assert result.exit_code == 1
    assert "H025 2:0 List tags should not be nested inside p tags. <ul>" in result.output

    write_to_file(tmp_file.name, b'<span title="<p>Bar</p>">Foo</span>')
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H025" not in result.output

    write_to_file(
        tmp_file.name,
        b'{% if tag|startswith:"<del>" %}\n{% if tag|startswith:"<ins>" %}\n{% endif %}\n{% endif %}',
    )
    result = runner.invoke(djlint, (tmp_file.name, "--profile=django"))
    assert result.exit_code == 0
    assert "H025" not in result.output

    write_to_file(tmp_file.name, b"<div><span>x</span>{# <div> #}</div>")
    result = runner.invoke(djlint, (tmp_file.name, "--profile=django"))
    assert result.exit_code == 0
    assert "H025" not in result.output

    write_to_file(
        tmp_file.name,
        b"""<div
    data-x="{{Func
        "a"}}">
</div>""",
    )
    result = runner.invoke(djlint, (tmp_file.name, "--profile=golang"))
    assert result.exit_code == 0
    assert "H025" not in result.output

    write_to_file(
        tmp_file.name,
        b"""  <div class="list-group-item">
    <h3 class="mb-3 text-center">
    </h3>
    <form method="post" action="{% url 'account_login' %}">
        <input type="hidden"
               value="{{ redirect_field_value }}" />
      <div class="mb-3 text-center">
      </div>
      <button type="submit" class="btn btn-primary w-100">
      </button>
    </form>
  </div>
  <div class="list-group-item text-center">
      <a href="{{ signup_url }}"
         class="link-underline link-underline-opacity-0 link-underline-opacity-100-hover">sign up</a>.
  </div>""",
    )
    result = runner.invoke(djlint, (tmp_file.name, "--profile=django"))
    assert "H025" not in result.output

    write_to_file(tmp_file.name, b"<col>")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H025" not in result.output

    write_to_file(tmp_file.name, b"<col />")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H025" not in result.output

    write_to_file(
        tmp_file.name,
        b"""<th {{ attrs }}>
    <a href="{% url %}">{{ content }}</a>
</th>""",
    )
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H025" not in result.output

    write_to_file(
        tmp_file.name,
        b"""<li{% if is_active %} class="active" {% endif %}>
    some content
</li>""",
    )
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H025" not in result.output

    write_to_file(tmp_file.name, b'<div id="example" {# for #}></div>')
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H025" not in result.output

    write_to_file(
        tmp_file.name, b'<input {# value="{{ driverId|default(\' asdf \') }}" /> #} value="this">'
    )
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H025" not in result.output

    write_to_file(
        tmp_file.name,
        b"""<button title="{% trans "text with ONE single ' quote" %}">
</button>""",
    )
    assert "H025" not in result.output

    write_to_file(tmp_file.name, b"</p></p>")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert result.exit_code == 1
    assert "H025 1:0" in result.output
    assert "H025 1:4" in result.output

    write_to_file(tmp_file.name, b"</p><p></p></p>")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert result.exit_code == 1
    assert "H025 1:0" in result.output
    assert "H025 1:11" in result.output

    write_to_file(
        tmp_file.name,
        b"""{% if foo.bar %}
<tr class="foo">
{% else %}
<tr>
{% endif %}
    <td>Foo</td>
</tr>""",
    )
    result = runner.invoke(djlint, (tmp_file.name, "--profile=jinja"))
    assert result.exit_code == 0
    assert "H025" not in result.output

    write_to_file(
        tmp_file.name,
        b"""<div>
{% if x %}
</div>
{% else %}
</div>
{% endif %}""",
    )
    result = runner.invoke(djlint, (tmp_file.name, "--profile=django"))
    assert result.exit_code == 0
    assert "H025" not in result.output

    write_to_file(tmp_file.name, b"<h1>blah <b>bold</h1>\n<p>blah</b> blah blah</p>")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert result.exit_code == 1
    assert "H025 1:9" in result.output
    assert "H025 2:7" in result.output

    write_to_file(
        tmp_file.name,
        b"{% if a %}<b>{% else %}<i>{% endif %}text{% if a %}</b>{% else %}</i>{% endif %}",
    )
    result = runner.invoke(djlint, (tmp_file.name, "--profile=django"))
    assert result.exit_code == 0
    assert "H025" not in result.output


def test_T027(runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes]) -> None:
    write_to_file(tmp_file.name, b"<a href=\"{{- blah 'asdf' }}\">")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "T028" not in result.output


def test_H029(runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes]) -> None:
    write_to_file(tmp_file.name, b'<forM method="Post">')
    result = runner.invoke(djlint, (tmp_file.name,))
    assert result.exit_code == 1
    assert "H029" in result.output

    write_to_file(tmp_file.name, b'<forM method="post">')
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H029" not in result.output

    write_to_file(tmp_file.name, b'<a method="post">')
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H029" not in result.output


def test_H030(runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes]) -> None:
    """A name that merely ends in "name" does not carry the description."""
    write_to_file(tmp_file.name, b"<html>\nstuff\n</html>")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert result.exit_code == 1
    assert "H030 1:" in result.output

    write_to_file(tmp_file.name, b'<html>\n<meta name="description" content="nice"/>\n</html>')
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H030" not in result.output

    write_to_file(tmp_file.name, b'<html>\n<meta data-name="description" content="nice"/>\n</html>')
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H030 1:" in result.output


@pytest.mark.parametrize(
    "reported",
    [
        b"<p>a<br><br>b</p>",
        b"<p>a<br />\n<br />b</p>",
        b"<p><br>a</p>",
        b"<div>a<br></div>",
        b"<li>a<br/></li>",
    ],
)
def test_H036(runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes], reported: bytes) -> None:
    write_to_file(tmp_file.name, reported)
    result = runner.invoke(djlint, (tmp_file.name,))
    assert result.exit_code == 1
    assert "H036 1:" in result.output


@pytest.mark.parametrize(
    "quiet", [b"<p>Acme Ltd<br>1 High St<br>Springfield</p>", b"<address>a<br>b</address>", b"<br>"]
)
def test_H036_quiet(
    runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes], quiet: bytes
) -> None:
    """A break that is part of the content, as the html specification puts it."""
    write_to_file(tmp_file.name, quiet)
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H036" not in result.output


def test_rules_not_matched_in_ignored_block(
    runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes]
) -> None:
    write_to_file(tmp_file.name, b"<script><div class=test></script>")
    result = runner.invoke(djlint, (tmp_file.name,))

    assert result.exit_code == 0
    assert "H011 1:" not in result.output


def test_output_for_no_linebreaks(
    runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes]
) -> None:
    write_to_file(tmp_file.name, b"<a\n    class='asdf'></a>")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert result.exit_code == 1
    assert "<a\n" not in result.output

    write_to_file(tmp_file.name, b'<img\n    src="a.png">')
    result = runner.invoke(djlint, (tmp_file.name,))
    assert result.exit_code == 1

    assert "<img\n" not in result.output


def test_output_order(runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes]) -> None:
    write_to_file(tmp_file.name, b"<h1>asdf</h2>\n    <h3>asdf</h4>")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert result.exit_code == 1

    assert (
        """H025 1:0 Tag seems to be an orphan. <h1>
H025 1:8 Tag seems to be an orphan. </h2>
H025 2:4 Tag seems to be an orphan. <h3>
H025 2:12 Tag seems to be an orphan. </h4>"""
        in result.output
    )


def test_ignoring_rules(runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes]) -> None:
    write_to_file(
        tmp_file.name,
        b"""{# djlint:off H025,H026 #}
<p>
{# djlint:on #}

<!-- djlint:off H025-->
<p>
<!-- djlint:on -->

{% comment %} djlint:off H025 {% endcomment %}
<p>
{% comment %} djlint:on {% endcomment %}

{{!-- djlint:off H025 --}}
<p style="color:red">
{{!-- djlint:on --}}

{{ /* djlint:off H025 */ }}
<p>
{{ /* djlint:on */ }}

""",
    )
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H025" not in result.output
    assert "H021" in result.output

    write_to_file(
        tmp_file.name,
        b"""<div>

\t\t{# djlint:off H006 #}

\t\t<img src="{{ variable }}.webp" alt="stuff" />

\t\t{# djlint:on #}

</div>
""",
    )
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H006" not in result.output


def test_statistics_empty(runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes]) -> None:
    write_to_file(tmp_file.name, b"")
    result = runner.invoke(djlint, (tmp_file.name, "--statistics"))

    assert result.exit_code == 0
    assert "Statistics" in result.output


def test_statistics_with_results(runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes]) -> None:
    write_to_file(tmp_file.name, b'<div>\n<img src="x">\n<img src="y">\n')
    result = runner.invoke(djlint, (tmp_file.name, "--statistics"))

    assert result.exit_code == 1
    stats = result.output.split("Statistics", 1)[1].splitlines()
    counted = [line for line in stats if line.startswith(("H013", "H025"))]
    assert counted == [
        "H013 2 Img tag should have an alt attribute.",
        "H025 1 Tag seems to be an orphan.",
    ]


def test_statistics_counts_codes_of_custom_modules(
    capsys: pytest.CaptureFixture[str], basic_config: Config
) -> None:
    lint_message: dict[str, list[LintError]] = {
        "source.html": [{"code": "MY001a", "line": "1:0", "match": "x", "message": ""}]
    }

    assert build_stats_output((lint_message,), basic_config) == 1
    assert "MY001a 1" in capsys.readouterr().out


def test_H043(runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes]) -> None:
    write_to_file(tmp_file.name, b"<button>Save</button>")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert result.exit_code == 1
    assert "H043 1:" in result.output

    write_to_file(tmp_file.name, b'<button type="submit">Save</button>')
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H043" not in result.output

    write_to_file(tmp_file.name, b'<button data-type="a">Save</button>')
    result = runner.invoke(djlint, (tmp_file.name, "--include", "H043"))
    assert "H043 1:" in result.output

    write_to_file(tmp_file.name, b'<button {% if x %}type="button"{% endif %}>Save</button>')
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H043" not in result.output


@pytest.mark.parametrize(
    "head",
    [b"<title>P</title>", b"<title id='t'>P</title>", b'<title hx-swap-oob="true">P</title>'],
)
def test_H016_title_with_attributes(
    runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes], head: bytes
) -> None:
    document = b'<!DOCTYPE html><html lang="en"><head>%s</head><body>x</body></html>'
    write_to_file(tmp_file.name, document % head)
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H016" not in result.output


def test_H016_head_without_a_title(
    runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes]
) -> None:
    document = b'<!DOCTYPE html><html lang="en"><head>%s</head><body>x</body></html>'
    write_to_file(tmp_file.name, document % b'<meta charset="utf-8">')
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H016 1:" in result.output


def test_H022_remote_link(runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes]) -> None:
    write_to_file(tmp_file.name, b'<a href="http://example.com">x</a>')
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H022 1:" in result.output


@pytest.mark.parametrize(
    "quiet",
    [
        b'<a href="http://localhost:8000/admin/">x</a>',
        b'<a href="http://127.0.0.1:5432/health">x</a>',
        b'<a href="http://192.168.1.1/">x</a>',
        b'<a href="/docs" title="Set src=\'http://localhost\' in dev.ini">g</a>',
        b'<a data-href="http://example.com">x</a>',
    ],
)
def test_H022_loopback_and_prose(
    runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes], quiet: bytes
) -> None:
    write_to_file(tmp_file.name, quiet)
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H022" not in result.output


@pytest.mark.parametrize(
    ("source", "position"),
    [
        (b'<p class="x">see</p><a href="http://example.com">x</a>', "1:20"),
        (b'<div><a href="http://example.com">x</a></div>', "1:5"),
        (b'<a <b class="x"> <a href="http://example.com">x</a>', "1:17"),
    ],
)
def test_H022_is_reported_at_the_tag_holding_the_link(
    runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes], source: bytes, position: str
) -> None:
    write_to_file(tmp_file.name, source)
    result = runner.invoke(djlint, (tmp_file.name,))
    assert result.output.count("H022") == 1
    assert f"H022 {position} " in result.output


def test_H022_link_inside_an_unclosed_quote(
    runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes]
) -> None:
    write_to_file(tmp_file.name, b'<a title=\'x href="http://example.com">')
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H022" not in result.output


@pytest.mark.parametrize(
    "reported",
    [
        b'<script type="text/javascript" src="app.js"></script>',
        b'<style type="text/css">a{color:red}</style>',
        b'<link rel="stylesheet" type="text/css" href="a.css">',
        # The formatter drops these too, quoted or not.
        b"<script type=text/javascript></script>",
        b'<style type = "text/css">a{color:red}</style>',
        b"<link rel=stylesheet type=TEXT/CSS href=a.css>",
        b'<link type="text/css" href="a.css" rel="alternate stylesheet">',
        b"<script type=text/javascript/></script>",
        # A template tag in a bare value after the type is part of that value.
        b'<script type="text/javascript" src={{url}}></script>',
        b'<script type="text/javascript" src={{a}}{{b}}></script>',
        b'<script type="text/javascript" class=a{{ b }}></script>',
        b'<script type="text/javascript" src= {{ url }}></script>',
        b'<style type="text/css" data-x={% if a %}x{% endif %}></style>',
        b'<link rel="stylesheet" type="text/css" href={{ url }}>',
        # A quoted value after the type is read with its template tags whole.
        b'<script type="text/javascript" data-x="{{ "a type=b" }}"></script>',
        b'<script type="text/javascript" data-type="x" data-x="type=x" @type="y"></script>',
        # A later type that is the same default takes over as nothing new.
        b'<script type="text/javascript" type=text/javascript defer></script>',
        b"<style TYPE='text/css' type=\"text/css\"></style>",
    ],
)
def test_H024_covers_link_and_anchors_the_name(
    runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes], reported: bytes
) -> None:
    write_to_file(tmp_file.name, reported)
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H024 1:" in result.output


@pytest.mark.parametrize(
    "quiet",
    [
        b'<script type="module" src="a.js"></script>',
        b'<script data-type="text/css" src="a.js"></script>',
        b"<script type=text/javascript-x></script>",
        b"<script type=text/javascript{{ v }}></script>",
        b"<script type=\"text/javascript'></script>",
        # A type is only the default on the element it is the default for.
        b'<script type="text/css"></script>',
        b'<style type="text/javascript"></style>',
        b'<link type="text/javascript" rel="stylesheet" href="a.js">',
        b'<link type="text/css" rel="icon" href="a.css">',
        b'<script-x type="text/javascript"></script-x>',
        b'<link-x type="text/css" rel="stylesheet">',
        # Jinja's "-" would glue what is left onto the value or the tag name.
        b"<script type=text/javascript {{- s }}></script>",
        b'<script type="text/javascript" {%- if a %} async{% endif %}></script>',
        b'<script {{ a -}} type="text/javascript"></script>',
        b'<script type="text/javascript" {#- c #}></script>',
        b'<script {# c -#} type="text/javascript"></script>',
        # Another attribute, or a rel a template tag writes.
        b'<script @type="text/javascript"></script>',
        b'<style @type="text/css"></style>',
        b'<link rel="stylesheet" @type="text/css">',
        b"<link rel=\"{{ 'icon' if x else 'stylesheet' }}\" type=\"text/css\">",
        b"<link rel='{% if x %} stylesheet {% else %} icon {% endif %}' type=\"text/css\">",
        b'<link {% if x %} rel="stylesheet"{% endif %} type="text/css">',
        b'<link {{ attrs }} rel="stylesheet" type="text/css">',
        b"<link {# rel=stylesheet #} rel=preload as=style type=text/css href=a.css>",
        b'<script {# type="text/javascript" #}></script>',
        # A closer inside a string of a template tag does not end the tag.
        b"<script {{ 'data-note=\"' ~ '}} type=text/javascript x\"' }}></script>",
        b"<script {% set n = '%} type=text/javascript' %}></script>",
        # Of two types a browser reads the first, so dropping it changes the page.
        b'<script type="text/javascript" type="module"></script>',
        b'<script {% if a %}type="text/javascript"{% endif %} type="module"></script>',
        b'<style type="text/css" type="text/x"></style>',
        b'<link rel="stylesheet" type="text/css" type="text/x">',
        # So may a template tag after it, which can write a type of its own.
        b"<script type=text/javascript {{ attrs|safe }}></script>",
        b'<style type="text/css" {% attrs %}></style>',
        b'<link rel="stylesheet" type="text/css" {{ attrs }}>',
        b'<script type="text/javascript" data-x="{{ "a > b" }}" {{ attrs|safe }}></script>',
        b'<script type="text/javascript" data-x=\'{{ "it\'s" }}\' {% attrs %}></script>',
    ],
)
def test_H024_quiet(
    runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes], quiet: bytes
) -> None:
    write_to_file(tmp_file.name, quiet)
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H024" not in result.output


@pytest.mark.parametrize(
    "quiet",
    [
        b'<a href="{% url \'profile\' %}" data-src="lazy">p</a>',
        b'<div class="card" data-src="avatar"></div>',
        b"<form action=\" {% url 'search' %}\">f</form>",
        b'<a href="/static/doc.pdf">d</a>',
        b'<a href="/media/uploads/1.png">m</a>',
    ],
)
def test_D018_only_reports_a_hardcoded_route(
    runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes], quiet: bytes
) -> None:
    write_to_file(tmp_file.name, quiet)
    result = runner.invoke(djlint, (tmp_file.name, "--profile", "django"))
    assert "D018" not in result.output


@pytest.mark.parametrize(
    "reported", [b'<a href="/cart">c</a>', b'<div data-src="/table/1/log"></div>']
)
def test_D018_reports_a_hardcoded_route(
    runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes], reported: bytes
) -> None:
    write_to_file(tmp_file.name, reported)
    result = runner.invoke(djlint, (tmp_file.name, "--profile", "django"))
    assert "D018 1:" in result.output


def test_H043_steps_over_a_template_block(
    runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes]
) -> None:
    write_to_file(tmp_file.name, b'<button {% if n > 5 %}type="button"{% endif %}>S</button>')
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H043" not in result.output


@pytest.mark.parametrize(
    "quiet",
    [
        b'<div title="<button>x</button>">y</div>',
        b'<p title="a<br><br>b">x</p>',
        b"<p title=\"an <img src='a.png'>\">y</p>",
    ],
)
def test_tag_rules_skip_markup_inside_an_attribute_value(
    runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes], quiet: bytes
) -> None:
    write_to_file(tmp_file.name, quiet)
    result = runner.invoke(djlint, (tmp_file.name, "--include", "H017"))
    for code in ("H043", "H036", "H013", "H017"):
        assert code not in result.output, code


def test_H029_needs_a_name_boundary(
    runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes]
) -> None:
    write_to_file(tmp_file.name, b'<form data-method="POST" method="post"></form>')
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H029" not in result.output

    write_to_file(tmp_file.name, b'<form method="POST"></form>')
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H029 1:" in result.output


@pytest.mark.parametrize(
    "quiet",
    [
        b"<svg><G><PATH d='M0 0'/></G></svg>",
        b"<NAME>n</NAME>",
        b"<CACHE>c</CACHE>",
        b"<svg><clipPath id='a'/></svg>",
        b'<p title="x <DIV y">t</p>',
    ],
)
def test_H009_matches_what_the_formatter_fixes(
    runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes], quiet: bytes
) -> None:
    """The formatter does not know these, so the rule must not ask for them."""
    write_to_file(tmp_file.name, quiet)
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H009" not in result.output


@pytest.mark.parametrize("reported", [b"<DIV>d</DIV>", b"<NAV>n</NAV>", b"<Div>x</Div>"])
def test_H009_reports_an_uppercase_html_tag(
    runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes], reported: bytes
) -> None:
    write_to_file(tmp_file.name, reported)
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H009 1:" in result.output


def test_H013_accepts_a_valueless_alt(
    runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes]
) -> None:
    write_to_file(tmp_file.name, b'<img src="a.png" alt>')
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H013" not in result.output

    write_to_file(tmp_file.name, b'<img src="a.png">')
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H013 1:" in result.output


def test_T034_ignores_a_brace_inside_a_string(
    runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes]
) -> None:
    write_to_file(tmp_file.name, b'<div>{% trans "Save 50}% today" %}</div>')
    result = runner.invoke(djlint, (tmp_file.name, "--profile", "django"))
    assert "T034" not in result.output

    write_to_file(tmp_file.name, b"<div>{% if a }%</div>")
    result = runner.invoke(djlint, (tmp_file.name, "--profile", "django"))
    assert "T034 1:" in result.output


def test_T038_leaves_a_custom_paired_tag_alone(
    runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes]
) -> None:
    """Nothing opened it, so this one really is an orphan."""
    write_to_file(tmp_file.name, b"{% mytag %}x{% endmytag %}")
    result = runner.invoke(djlint, (tmp_file.name, "--profile", "django"))
    assert "T038" not in result.output

    write_to_file(tmp_file.name, b"{% endmytag %}")
    result = runner.invoke(djlint, (tmp_file.name, "--profile", "django"))
    assert "T038 1:" in result.output


def test_T027_ignores_a_delimiter_inside_a_string(
    runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes]
) -> None:
    write_to_file(tmp_file.name, b"{{ x|default('}}') }}")
    result = runner.invoke(djlint, (tmp_file.name, "--profile", "jinja"))
    assert "T027" not in result.output

    write_to_file(tmp_file.name, b'{% trans "oops %}')
    result = runner.invoke(djlint, (tmp_file.name, "--profile", "django"))
    assert "T027 1:" in result.output


def test_H037_counts_a_valueless_attribute(
    runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes]
) -> None:
    write_to_file(tmp_file.name, b"<input required required>")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H037 1:" in result.output

    write_to_file(tmp_file.name, b'<input required type="a">')
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H037" not in result.output


def test_H012_sees_past_a_template_tag(
    runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes]
) -> None:
    write_to_file(tmp_file.name, b'<div {{ attrs }} class = "x">y</div>')
    result = runner.invoke(djlint, (tmp_file.name, "--profile", "django"))
    assert "H012 1:" in result.output


@pytest.mark.parametrize(
    "reported",
    [
        b"{% if a|d  b %}{% endif %}",
        b"{% if a(b)  c %}{% endif %}",
        b"{% if a:b  c %}{% endif %}",
        b"{{ a|d  b }}",
    ],
)
def test_T032_sees_a_tag_holding_a_filter_or_call(
    runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes], reported: bytes
) -> None:
    write_to_file(tmp_file.name, reported)
    result = runner.invoke(djlint, (tmp_file.name, "--profile", "django"))
    assert "T032 1:" in result.output


def test_T032_leaves_spaces_inside_a_string(
    runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes]
) -> None:
    """A run of spaces inside a string is content."""
    write_to_file(tmp_file.name, b'{% trans "a  b" %}')
    result = runner.invoke(djlint, (tmp_file.name, "--profile", "django"))
    assert "T032" not in result.output

    # an escaped quote does not end the string
    write_to_file(tmp_file.name, b'{{ x|default:"a \\"b  c\\" d" }}')
    result = runner.invoke(djlint, (tmp_file.name, "--profile", "django"))
    assert "T032" not in result.output


def test_T040_allows_an_empty_literal_feeding_a_filter(
    runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes]
) -> None:
    write_to_file(tmp_file.name, b'{% extends ""|default:"base.html" %}')
    result = runner.invoke(djlint, (tmp_file.name, "--profile", "django"))
    assert "T040" not in result.output

    write_to_file(tmp_file.name, b'{% extends "" %}')
    result = runner.invoke(djlint, (tmp_file.name, "--profile", "django"))
    assert "T040 1:" in result.output


@pytest.mark.parametrize(
    ("quiet", "profile"),
    [
        (b"<p title=\"<img src='/static/a.png'>\">x</p>", "django"),
        (b"<p title=\"<a href='javascript:x()'>\">x</p>", "html"),
        (b"<p title=\"<div style='a'>\">y</p>", "html"),
        (b"<p title=\"<a href='http://x.com'>\">x</p>", "html"),
        (b'<p title="<div class=x>">y</p>', "html"),
        (b'<p title="<html>">y</p>', "html"),
        (b"<p title=\"<img SRC='a'>\">y</p>", "html"),
        (b"<p title=\"<div id = 'a'>\">y</p>", "html"),
        (b"<p title=\"<a href='/x'>\">y</p>", "django"),
        (b"<p title=\"<a href='/x'>\">y</p>", "jinja"),
        (b"<p title=\"<script type='text/javascript'>\">y</p>", "html"),
        (b"<p title=\"<div class=''>\">y</p>", "html"),
        (b"<p title=\"<form method='POST' action=' x'>\">y</p>", "html"),
        (b'<p title="press tabindex=2 now">y</p>', "html"),
        (b"<p title=\"<div role='buton'>\">y</p>", "html"),
    ],
)
def test_tag_rules_ignore_markup_written_in_an_attribute_value(
    runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes], quiet: bytes, profile: str
) -> None:
    write_to_file(tmp_file.name, quiet)
    result = runner.invoke(djlint, (tmp_file.name, "--profile", profile))
    for code in (
        "D004",
        "H019",
        "H021",
        "H022",
        "H011",
        "H005",
        "H008",
        "H010",
        "H012",
        "D018",
        "J018",
        "H024",
        "H026",
        "H029",
        "H033",
        "H046",
        "H051",
    ):
        assert code not in result.output, code


def test_rules_see_past_a_template_tag_holding_a_bracket(
    runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes]
) -> None:
    write_to_file(tmp_file.name, b'<div {% if n > 5 %}id="a"{% endif %} style="color:red">y</div>')
    result = runner.invoke(djlint, (tmp_file.name, "--profile", "django"))
    assert "H021 1:" in result.output

    write_to_file(tmp_file.name, b'<a {% if n > 5 %}id="a"{% endif %} href="javascript:x()">y</a>')
    result = runner.invoke(djlint, (tmp_file.name, "--profile", "django"))
    assert "H019 1:" in result.output


@pytest.mark.parametrize(
    ("source", "profile", "code"),
    [
        (b'<script {{{attrs}}} type="text/javascript"></script>', "handlebars", "H024"),
        (b"<img src=\"a.png\" {{ {'class': 'x'}|xmlattr }}>", "jinja", "H013"),
        (b"<div {{ attrs }} class=''>y</div>", "django", "H008"),
        (b"<div x-data={a:1} class='a'>y</div>", "html", "H008"),
    ],
)
def test_rules_see_past_a_template_tag_holding_braces(
    runner: CliRunner,
    tmp_file: _TemporaryFileWrapper[bytes],
    source: bytes,
    profile: str,
    code: str,
) -> None:
    write_to_file(tmp_file.name, source)
    result = runner.invoke(djlint, (tmp_file.name, "--profile", profile))
    assert f"{code} 1:" in result.output


@pytest.mark.parametrize(
    ("quiet", "code"),
    [
        (b'<a data-href="javascript:x()">y</a>', "H019"),
        (b'<div data-style="color:red">y</div>', "H021"),
    ],
)
def test_a_name_ending_in_a_known_one_is_not_it(
    runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes], quiet: bytes, code: str
) -> None:
    write_to_file(tmp_file.name, quiet)
    result = runner.invoke(djlint, (tmp_file.name,))
    assert code not in result.output


def test_T001_ignores_a_delimiter_inside_a_string(
    runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes]
) -> None:
    write_to_file(tmp_file.name, b"{{ x|default('}}') }}")
    result = runner.invoke(djlint, (tmp_file.name, "--profile", "jinja"))
    assert "T001" not in result.output

    write_to_file(tmp_file.name, b"{{x}}")
    result = runner.invoke(djlint, (tmp_file.name, "--profile", "jinja"))
    assert "T001 1:" in result.output


def test_T001_reads_a_tag_to_the_brace_that_balances_it(
    runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes]
) -> None:
    write_to_file(tmp_file.name, b'{{ f({"a": {"b": 1}}) }}')
    result = runner.invoke(djlint, (tmp_file.name, "--profile", "nunjucks"))
    assert "T001" not in result.output

    # the dict closes against the tag, which is then not padded
    write_to_file(tmp_file.name, b'{{ {"a": 1}}}')
    result = runner.invoke(djlint, (tmp_file.name, "--profile", "nunjucks"))
    assert "T001 1:" in result.output

    # a brace left open does not swallow the tag
    write_to_file(tmp_file.name, b"{{ a { }}<p>{{x}}</p>")
    result = runner.invoke(djlint, (tmp_file.name, "--profile", "nunjucks"))
    assert "T001 1:" in result.output
    assert "T027" not in result.output


def test_H016_does_not_take_an_svg_title_for_the_document_title(
    runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes]
) -> None:
    write_to_file(tmp_file.name, b"<html><body><svg><title>t</title></svg></body></html>")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H016 1:" in result.output

    write_to_file(tmp_file.name, b"<html><head><title>t</title></head><body>x</body></html>")
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H016" not in result.output


def test_a_rule_still_sees_what_two_inline_comments_surround(
    runner: CliRunner, tmp_file: _TemporaryFileWrapper[bytes]
) -> None:
    write_to_file(tmp_file.name, b'{# a #}<img src="x.png">{# b #}')
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H013 1:" in result.output

    write_to_file(tmp_file.name, b'{# a <img src="x.png"> b #}')
    result = runner.invoke(djlint, (tmp_file.name,))
    assert "H013" not in result.output
