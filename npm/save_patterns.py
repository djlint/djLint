"""Save the patterns djLint compiles with each profile, for a package to come with.

npm/build.py runs this with djLint and what uv.lock pins, and takes the file
that patterns.py leaves. What a project's own settings add is compiled on its
first run, and saved then.
"""

from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory

# For the patterns they compile.
import djlint.github_output
import djlint.output
import djlint.sarif_output
from djlint.api import format_text, lint_text, load_config
from djlint.patterns import save_patterns
from djlint.settings import _PROFILES  # noqa: PLC2701

# Some patterns are compiled only for a template that has what they look for.
TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><title>{{ title }}</title>
<style>body{margin:0;color:red}</style>
<script>var a={b:1,c:[1,2]};function f(){return a}</script></head>
<body class="{% if x %}a{% endif %}" style="margin:0;color:red" data-x='{"a": 1, "b": 2}'>
{% load static %}{% block content %}{# note #}<!-- note --><p>&nbsp;&copy;{{ a|upper }}</p>
<pre> a </pre>{% if a %}{% for b in a %}<a href="{% url 'b' %}">{{ b }}</a>{% endfor %}{% endif %}
{% endblock %}{{#if b}}<br>{{/if}}{{ if .c }}<img src="a.png">{{ end }}
</body></html>
"""

with TemporaryDirectory() as folder:
    # Without it, djLint looks for settings and rules in the folders above.
    Path(folder, "djlint.toml").touch()
    for profile in sorted(_PROFILES):
        config = load_config(folder, python_rules=False, profile=profile)
        lint_text(config, TEMPLATE)
        format_text(config, TEMPLATE)
save_patterns()
