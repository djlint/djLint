// Builds everything the demo downloads into public/static/py/, so the site
// serves it all itself: Pyodide, a wheel of djLint from this checkout and the
// wheels it depends on, a Pyodide lock file that names them, and the part of
// Python's standard library they can import. The wheels and the library are
// minified by demo_python.py. Next to each file go copies compressed with
// brotli and gzip, which worker.ts sends instead to browsers that take them.
// With the lock file the demo loads every package at once, in parallel, which
// takes about a second less than resolving them in the browser with micropip.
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
import { brotliCompress, constants, gzip } from "node:zlib";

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

// A lock file only works with the Pyodide it was made by.
const worker = readFileSync(path.join(DOCS, "public/static/js/worker.js"), "utf8");
if (!worker.includes(`/static/py/${CORE}/`)) {
  throw new Error(`public/static/js/worker.js must load Pyodide from /static/py/${CORE}/`);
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

const { djlint } = packages;
if (!djlint) {
  throw new Error("micropip.freeze() left out djlint");
}
const wheels = await Promise.all(
  Object.entries(packages).map(async ([name, entry]) => {
    if (name === "djlint") {
      // With its folder telling builds apart, the file name leaves out the
      // commit: Workers answers a `+` in a path with a redirect to `%2B`, a
      // round trip before the download starts. Pyodide installs the wheel
      // from its contents, so the version it reports still names the commit.
      const file = path.posix.basename(wheelPath).replace(/\+[^-]+/u, "");
      return { entry, file, wheel: pyodide.FS.readFile(wheelPath) };
    }
    return { entry, file: path.posix.basename(entry.file_name), wheel: await download(entry) };
  }),
);
// Each wheel minified, in a folder named after its hash, relative to the lock
// file. Its URL changes with its bytes, so _headers lets browsers keep it for a
// year, whatever version or commit it was built from.
/** @type {Map<string, Uint8Array>} */
const files = new Map();
pyodide.FS.mkdirTree("/wheels");
for (const { entry, file, wheel } of wheels) {
  const scratch = `/wheels/${file}`;
  pyodide.FS.writeFile(scratch, wheel);
  pyodide.runPython(`minify_wheel(${JSON.stringify(scratch)})`);
  const minified = pyodide.FS.readFile(scratch);
  entry.sha256 = sha256(minified);
  entry.file_name = `${entry.sha256.slice(0, 16)}/${file}`;
  files.set(entry.file_name, minified);
}

// The standard library of the npm package's Pyodide, cut down.
const kept = /** @type {string[]} */ (
  JSON.parse(String(pyodide.runPython(`import json; json.dumps(trim(${boot}, "/stdlib.zip"))`)))
);

rmSync(OUT, { recursive: true, force: true });
for (const [file, data] of files) {
  mkdirSync(path.join(OUT, path.posix.dirname(file)), { recursive: true });
  writeFileSync(path.join(OUT, file), data);
}
const core = path.join(OUT, CORE);
mkdirSync(core, { recursive: true });
for (const file of ["pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm"]) {
  copyFileSync(path.join(DOCS, "node_modules/pyodide", file), path.join(core, file));
}
writeFileSync(path.join(OUT, "pyodide-lock.json"), JSON.stringify({ info: frozen.info, packages }));
const stdlibPath = path.join(OUT, "python_stdlib.zip");
writeFileSync(stdlibPath, pyodide.FS.readFile("/stdlib.zip"));

// What the demo does, with each profile and with the CSS and JavaScript
// formatters, on what the site serves, so a module these runs need fails the
// build and not the demo if it's left out or raises once minified.
const check = await loadPyodide({
  indexURL: core,
  lockFileContents: { info: frozen.info, packages },
  packageBaseUrl: OUT,
  stdLibURL: stdlibPath,
});
const installed = (await check.loadPackage("djlint")).map(({ name }) => name);
if (installed.length !== Object.keys(packages).length) {
  throw new Error(`Pyodide installed only ${installed.join(", ")} of the lock file`);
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

// Each file compressed at the highest level of each coding worker.ts sends,
// when that makes it smaller. Brotli beats gzip on every file here, so
// worker.ts tries it first. Zstd at its highest level comes out between the
// two, and every browser that takes zstd takes brotli, so it gets no copy.
const brotli = promisify(brotliCompress);
const gzipped = promisify(gzip);
/** @type {Record<string, (data: Buffer) => Promise<Buffer>>} */
const compressors = {
  ".br": async (data) =>
    brotli(data, {
      params: {
        [constants.BROTLI_PARAM_QUALITY]: constants.BROTLI_MAX_QUALITY,
        [constants.BROTLI_PARAM_LGWIN]: constants.BROTLI_MAX_WINDOW_BITS,
        [constants.BROTLI_PARAM_SIZE_HINT]: data.length,
      },
    }),
  ".gz": async (data) => gzipped(data, { level: constants.Z_BEST_COMPRESSION }),
};
await Promise.all(
  readdirSync(OUT, { recursive: true, withFileTypes: true })
    .filter((entry) => entry.isFile())
    .flatMap((entry) => {
      const file = path.join(entry.parentPath, entry.name);
      const data = readFileSync(file);
      return Object.entries(compressors).map(async ([suffix, compress]) => {
        const compressed = await compress(data);
        if (compressed.length < data.length) {
          writeFileSync(`${file}${suffix}`, compressed);
        }
      });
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
  `Demo: ${djlint.file_name} with ${Object.keys(packages).length - 1} dependencies, ` +
    `${kept.length} standard modules in ${size(`${stdlibPath}.br`)} with brotli, of ${size(fullStdlib)}`,
);
