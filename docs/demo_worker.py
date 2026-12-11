"""Run djLint for the online demo.

demo-lock.mjs packs this into the archive the demo unpacks into
site-packages, and public/static/js/worker.js imports it from there.
"""

from __future__ import annotations

import json

from djlint.api import format_text, lint_text, load_config


def run(html: str, options: str) -> str:
    """Format and lint a template.

    Takes djlint.api.load_config's keyword arguments as JSON, and gives back
    JSON with the formatted template, the findings on the original and what
    djLint warned about the settings.
    """
    # Every edit is a run of its own, so it gets every warning, not only the
    # ones this process hasn't printed yet.
    warnings: list[str] = []
    config = load_config(**json.loads(options), on_warning=warnings.append)
    findings = [
        {
            "code": finding.code,
            "column": finding.column,
            "end_column": finding.end_column,
            "end_line": finding.end_line,
            "line": finding.line,
            "message": finding.message,
        }
        for finding in lint_text(config, html)
    ]
    return json.dumps({
        "findings": findings,
        "html": format_text(config, html).rstrip(),
        "warnings": warnings,
    })
