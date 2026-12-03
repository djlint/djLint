// Builds everything the demo downloads into public/static/py/, so the site
// serves it all itself: Pyodide, one archive of djLint built from this
// checkout and the packages it depends on, and the part of Python's standard
// library they can import, the last two minified by demo_python.py. Next to
// each file goes a copy compressed with brotli, which worker.ts sends instead.
// The demo unpacks the archive into site-packages. One archive takes one
// request instead of a lock file and a wheel per package, and compresses
// better than the wheels one by one.
/// <reference types="emscripten" />
/** @import { Lockfile, LockfilePackage } from "pyodide" */
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import {
  copyFileSync,
  mkdirSync,
  readFileSync,
  readdirSync,
  rmSync,
  statSync,
  writeFileSync,
} from "node:fs";
import path from "node:path";
import process from "node:process";
import { promisify } from "node:util";
import { brotliCompress, constants } from "node:zlib";

import { loadPyodide, version } from "pyodide";

const DOCS = import.meta.dirname;
// Installed in the Pyodide below, so it minifies for the Python the demo runs.
const PYTHON_MINIFIER = "python-minifier==3.4.0";
const REPO = path.dirname(DOCS);
const OUT = path.join(DOCS, "public/static/py");
// Pyodide's own builds of packages, which its lock file names relative to this.
const CDN = `https://cdn.jsdelivr.net/pyodide/v${version}/full/`;
// Where the npm package's Pyodide goes, in a folder named after its version, so
// _headers lets browsers keep it for a year.
const CORE = `pyodide/${version}`;

// The worker loads this Pyodide and gives it a lock file with no packages, for
// its ABI.
const { info } = /** @type {Lockfile} */ (
  JSON.parse(readFileSync(path.join(DOCS, "node_modules/pyodide/pyodide-lock.json"), "utf8"))
);
const worker = readFileSync(path.join(DOCS, "public/static/js/worker.js"), "utf8");
if (!worker.includes(`/static/py/${CORE}/`)) {
  throw new Error(`public/static/js/worker.js must load Pyodide from /static/py/${CORE}/`);
}
if (!worker.includes(`abi_version: "${info.abi_version}"`)) {
  throw new Error(`public/static/js/worker.js must give Pyodide ABI ${info.abi_version}`);
}

/**
 * @param {Uint8Array} data
 * @returns {string} Its SHA-256, in hex.
 */
function sha256(data) {
  return createHash("sha256").update(data).digest("hex");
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
await pyodide.runPythonAsync(`
import micropip

await micropip.install("emfs:${wheelPath}")
`);

const frozen = /** @type {Lockfile} */ (
  JSON.parse(String(pyodide.runPython("import micropip; micropip.freeze()")))
);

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

/**
 * Downloads a dependency's wheel, as the lock file names it.
 * @param {LockfilePackage} entry - The wheel's entry in the lock file.
 * @returns {Promise<Uint8Array>} The wheel.
 */
async function download(entry) {
  const url = entry.file_name.startsWith("https://")
    ? entry.file_name
    : CDN + path.posix.basename(entry.file_name);
  const response = await fetch(url);
  if (!response.ok) {
    throw new Error(`${url}: ${response.status} ${response.statusText}`);
  }
  const wheel = new Uint8Array(await response.arrayBuffer());
  if (sha256(wheel) !== entry.sha256) {
    throw new Error(`${url} doesn't match its hash in the lock file`);
  }
  return wheel;
}

// The wheels, packed into one archive with their modules minified.
pyodide.FS.mkdirTree("/wheels");
const wheels = await Promise.all(
  Object.entries(packages).map(async ([name, entry]) => {
    if (name === "djlint") {
      return wheelPath;
    }
    const scratch = `/wheels/${path.posix.basename(entry.file_name)}`;
    pyodide.FS.writeFile(scratch, await download(entry));
    return scratch;
  }),
);
pyodide.runPython(`bundle(${JSON.stringify(wheels)}, "/packages.zip")`);

// The standard library of the npm package's Pyodide, cut down.
const kept = /** @type {string[]} */ (
  JSON.parse(String(pyodide.runPython(`import json; json.dumps(trim(${boot}, "/stdlib.zip"))`)))
);

rmSync(OUT, { recursive: true, force: true });
const core = path.join(OUT, CORE);
mkdirSync(core, { recursive: true });
for (const file of ["pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm"]) {
  copyFileSync(path.join(DOCS, "node_modules/pyodide", file), path.join(core, file));
}
const packagesPath = path.join(OUT, "packages.zip");
writeFileSync(packagesPath, pyodide.FS.readFile("/packages.zip"));
const stdlibPath = path.join(OUT, "python_stdlib.zip");
writeFileSync(stdlibPath, pyodide.FS.readFile("/stdlib.zip"));

// What the demo does, with each profile and with the CSS and JavaScript
// formatters, on what the site serves, so a module these runs need fails the
// build and not the demo if it's left out or raises once minified.
const check = await loadPyodide({
  indexURL: core,
  lockFileContents: { info, packages: {} },
  stdLibURL: stdlibPath,
});
const sitePackages = String(check.runPython("import site; site.getsitepackages()[0]"));
// A Uint8Array: Pyodide takes no Node Buffer.
check.unpackArchive(new Uint8Array(readFileSync(packagesPath)), "zip", {
  extractDir: sitePackages,
});
check.runPython("import importlib; importlib.invalidate_caches()");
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

// Each file compressed with brotli at its highest level, when that makes it
// smaller, for worker.ts to send. Zstd at its highest level comes out bigger
// for every file, and every browser that takes zstd takes brotli.
const brotli = promisify(brotliCompress);
await Promise.all(
  readdirSync(OUT, { recursive: true, withFileTypes: true })
    .filter((entry) => entry.isFile())
    .map(async (entry) => {
      const file = path.join(entry.parentPath, entry.name);
      const data = readFileSync(file);
      const compressed = await brotli(data, {
        params: {
          [constants.BROTLI_PARAM_QUALITY]: constants.BROTLI_MAX_QUALITY,
          [constants.BROTLI_PARAM_LGWIN]: constants.BROTLI_MAX_WINDOW_BITS,
          [constants.BROTLI_PARAM_SIZE_HINT]: data.length,
        },
      });
      if (compressed.length < data.length) {
        writeFileSync(`${file}.br`, compressed);
      }
    }),
);

/**
 * @param {string} file
 * @returns {string} Its size.
 */
function size(file) {
  return `${Math.round(statSync(file).size / 1024)} KiB`;
}
const fullStdlib = path.join(DOCS, "node_modules/pyodide/python_stdlib.zip");
console.log(
  `Demo: ${path.posix.basename(wheelPath)} and ${wheels.length - 1} dependencies in ` +
    `${size(`${packagesPath}.br`)} with brotli, ${kept.length} standard modules in ` +
    `${size(`${stdlibPath}.br`)} of ${size(fullStdlib)}`,
);
