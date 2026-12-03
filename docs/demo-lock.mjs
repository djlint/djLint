// Builds what the demo installs: a wheel of djLint from this checkout, a
// Pyodide lock file that names it and its dependencies, and the part of
// Python's standard library they can import, into public/static/py/. The
// wheel and the library are minified by demo_python.py.
// With the lock file the demo loads every package at once, in parallel, which
// takes about a second less than resolving them in the browser with micropip.
/// <reference types="emscripten" />
/** @import { Lockfile, LockfilePackage } from "pyodide" */
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { mkdirSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from "node:fs";
import path from "node:path";
import process from "node:process";

import { loadPyodide, version } from "pyodide";

const DOCS = import.meta.dirname;
// Installed in the Pyodide below, so it minifies for the Python the demo runs.
const PYTHON_MINIFIER = "python-minifier==3.4.0";
const REPO = path.dirname(DOCS);
const OUT = path.join(DOCS, "public/static/py");
const CDN = `https://cdn.jsdelivr.net/pyodide/v${version}/full/`;

// The worker loads Pyodide from the CDN, and a lock file only works with the
// Pyodide it was made by.
const worker = readFileSync(path.join(DOCS, "public/static/js/worker.js"), "utf8");
if (!worker.includes(CDN)) {
  throw new Error(`public/static/js/worker.js must load Pyodide ${version} from ${CDN}`);
}

/** @returns {string} The commit, which the demo shows next to the version. */
function commit() {
  const { GITHUB_SHA, WORKERS_CI_COMMIT_SHA } = process.env;
  const sha = WORKERS_CI_COMMIT_SHA ?? GITHUB_SHA;
  if (sha) {
    return sha.slice(0, 7);
  }
  try {
    return execFileSync("git", ["rev-parse", "--short=7", "HEAD"], {
      cwd: REPO,
      encoding: "utf8",
    }).trim();
  } catch {
    return "";
  }
}

const pyodide = await loadPyodide();
// What Pyodide loads to start, before anything else adds to it.
const boot = String(pyodide.runPython("import json, sys; json.dumps(sorted(sys.modules))"));
await pyodide.loadPackage("micropip");
await pyodide.runPythonAsync(`
import micropip

await micropip.install("${PYTHON_MINIFIER}")
`);
pyodide.runPython(readFileSync(path.join(DOCS, "demo_python.py"), "utf8"));

// The checkout is copied rather than mounted, so the build reads no
// __pycache__ or compiled module, and writes nothing into it.
const BUILD = "/build";
pyodide.FS.mkdirTree(BUILD);
for (const name of ["pyproject.toml", "README.md", "LICENSE", "LICENSE-THIRD-PARTY"]) {
  pyodide.FS.writeFile(`${BUILD}/${name}`, readFileSync(path.join(REPO, name)));
}
for (const entry of readdirSync(path.join(REPO, "src/djlint"), {
  recursive: true,
  withFileTypes: true,
})) {
  const relative = path.relative(REPO, path.join(entry.parentPath, entry.name));
  if (!entry.isFile() || /__pycache__|\.(pyc|pyd|so)$/u.test(relative)) {
    continue;
  }
  const target = `${BUILD}/${relative.replaceAll("\\", "/")}`;
  pyodide.FS.mkdirTree(path.posix.dirname(target));
  pyodide.FS.writeFile(target, readFileSync(path.join(REPO, relative)));
}

// A string literal in Python too.
const commitLiteral = JSON.stringify(commit());
const wheelPath = String(
  await pyodide.runPythonAsync(`
import os
import re

import micropip

COMMIT = ${commitLiteral}

await micropip.install("hatchling")
from hatchling.build import build_wheel

os.chdir("${BUILD}")
if COMMIT:
    with open("pyproject.toml", encoding="utf-8") as f:
        pyproject = f.read()
    pyproject = re.sub(r'(?m)^version = "([^"]+)"$', rf'version = "\\1+g{COMMIT}"', pyproject, count=1)
    with open("pyproject.toml", "w", encoding="utf-8") as f:
        f.write(pyproject)
"/dist/" + build_wheel("/dist")
`),
);
pyodide.runPython(`minify_wheel(${JSON.stringify(wheelPath)})`);
await pyodide.runPythonAsync(`
import micropip

await micropip.install("emfs:${wheelPath}")
`);

const frozen = /** @type {Lockfile} */ (
  JSON.parse(String(pyodide.runPython("import micropip; micropip.freeze()")))
);
const wheel = pyodide.FS.readFile(wheelPath);
const wheelName = path.posix.basename(wheelPath);

// Only djLint and what it depends on, not all of Pyodide's packages.
/** @type {Record<string, LockfilePackage>} */
const packages = {};
const queue = ["djlint"];
for (const name of queue) {
  if (name in packages) {
    continue;
  }
  const entry = frozen.packages[name];
  if (!entry) {
    throw new Error(`micropip.freeze() left out ${name}`);
  }
  packages[name] = entry;
  queue.push(...entry.depends);
}
// Relative to the lock file. The wheel sits in a folder named after its hash,
// so its URL changes with its bytes and _headers lets browsers keep it for a
// year, whatever version or commit it was built from. With the folder telling
// builds apart, the file name leaves out the commit: Workers answers a `+` in
// a path with a redirect to `%2B`, a round trip before the download starts.
// Pyodide installs the wheel from its contents, so the version it reports
// still names the commit.
const sha256 = createHash("sha256").update(wheel).digest("hex");
const wheelFile = `${sha256.slice(0, 16)}/${wheelName.replace(/\+[^-]+/u, "")}`;
const { djlint } = packages;
if (!djlint) {
  throw new Error("micropip.freeze() left out djlint");
}
djlint.file_name = wheelFile;
djlint.sha256 = sha256;
for (const [name, entry] of Object.entries(packages)) {
  if (name !== "djlint" && !entry.file_name.startsWith("https://")) {
    entry.file_name = CDN + path.posix.basename(entry.file_name);
  }
}

// The standard library of the Pyodide on the CDN, which is the npm package's,
// cut down.
const kept = /** @type {string[]} */ (
  JSON.parse(String(pyodide.runPython(`import json; json.dumps(trim(${boot}, "/stdlib.zip"))`)))
);

rmSync(OUT, { recursive: true, force: true });
mkdirSync(OUT, { recursive: true });
mkdirSync(path.join(OUT, path.posix.dirname(wheelFile)));
writeFileSync(path.join(OUT, wheelFile), wheel);
writeFileSync(path.join(OUT, "pyodide-lock.json"), JSON.stringify({ info: frozen.info, packages }));
const stdlibPath = path.join(OUT, "python_stdlib.zip");
writeFileSync(stdlibPath, pyodide.FS.readFile("/stdlib.zip"));

// What the demo does, with each profile and with the CSS and JavaScript
// formatters, on that standard library, so a module these runs need fails the
// build and not the demo if it's left out or raises once minified. djLint is
// installed as in the browser, and its dependencies are copied over.
const check = await loadPyodide({
  lockFileContents: { info: frozen.info, packages: { djlint: { ...djlint, depends: [] } } },
  packageBaseUrl: OUT,
  stdLibURL: stdlibPath,
});
const dependencies = JSON.stringify(Object.keys(packages).filter((name) => name !== "djlint"));
const files = /** @type {string[]} */ (
  JSON.parse(
    String(
      pyodide.runPython(`
import json
from importlib import metadata

json.dumps([str(file.locate()) for name in ${dependencies} for file in metadata.files(name) or ()])
`),
    ),
  )
);
for (const file of files) {
  check.FS.mkdirTree(path.posix.dirname(file));
  check.FS.writeFile(file, pyodide.FS.readFile(file));
}
if (!(await check.loadPackage("djlint")).some(({ name }) => name === "djlint")) {
  throw new Error("Pyodide could not install djLint on the cut standard library");
}
check.runPython(`
from importlib import metadata

from js import Object
from pyodide.ffi import to_js

from djlint.api import format_text, lint_text, load_config
from djlint.settings import _PROFILES

TEMPLATE = """---
title: demo
---
<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><title>{{ title }}</title>
<style>body{margin:0;color:red}</style>
<script>var a={b:1,c:[1,2]};function f(){return a}</script></head>
<body class="{% if x %}a{% endif %}" data-x='{"a": 1, "b": 2}' onclick="f({a: 1, b: 2})">
{% load static %}{% block content %}{# note #}<!-- note --><p>&nbsp;&copy;{{ a|upper }}</p>
{% endblock %}{{#if b}}<br>{{/if}}{{ if .c }}<img src="a.png">{{ end }}
</body></html>
"""
everything = {
    "close_void_tags": True,
    "custom_blocks": "toc",
    "format_attribute_js_json": True,
    "format_attribute_template_tags": True,
    "format_css": True,
    "format_js": True,
    "ignore": "H000",
    "max_line_length": 40,
    "name_endblocks": True,
    "preserve_blank_lines": True,
    "quote_style": "single",
    "sort_attributes": True,
    "sort_load_tags": True,
}
metadata.version("djlint")
for options in [everything, *({"profile": profile} for profile in sorted(_PROFILES))]:
    warnings = []
    config = load_config(**options, on_warning=warnings.append)
    findings = [finding._asdict() for finding in lint_text(config, TEMPLATE)]
    to_js(
        {"findings": findings, "html": format_text(config, TEMPLATE), "warnings": warnings},
        create_pyproxies=False,
        dict_converter=Object.fromEntries,
    )
`);

/**
 * @param {string} file
 * @returns {string} Its size.
 */
function size(file) {
  return `${Math.round(statSync(file).size / 1024)} KiB`;
}
const fullStdlib = path.join(DOCS, "node_modules/pyodide/python_stdlib.zip");
console.log(
  `Demo: ${wheelName} with ${Object.keys(packages).length - 1} dependencies, ` +
    `${kept.length} standard modules in ${size(stdlibPath)} of ${size(fullStdlib)}`,
);
