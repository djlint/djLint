// Builds everything the demo downloads into public/static/py/, so the site
// serves it all itself: Pyodide, one archive of djLint built from this
// checkout, the packages it depends on and demo_worker.py, and the part of
// Python's standard library they can import, the last two minified by
// demo_python.py. Next to each file goes a copy compressed with brotli, which
// worker.ts sends instead. The demo unpacks the archive into site-packages.
// One archive takes one request instead of a lock file and a wheel per
// package, and compresses better than the wheels one by one.
//
// Pyodide goes in a folder named after its version and the archives are named
// after their content, so _headers lets browsers keep every file for a year.
// The archives' names and the version the demo shows go to the JSON file the
// only argument names, for astro.config.mjs to hand to the page.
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
const [MANIFEST] = process.argv.slice(2);
if (!MANIFEST) {
  throw new Error("usage: node demo-lock.mjs MANIFEST");
}
const REPO = path.dirname(DOCS);
const OUT = path.join(DOCS, "public/static/py");
// Pyodide's own builds of packages, which its lock file names relative to this.
const CDN = `https://cdn.jsdelivr.net/pyodide/v${version}/full/`;
// Where the npm package's Pyodide goes.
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

/**
 * @returns {string} The commit, which the demo shows next to the version. It stays out of the
 * wheel, so the archive changes only with djLint and the packages.
 */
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
const sitePackages = String(pyodide.runPython("import site; site.getsitepackages()[0]"));
pyodide.FS.writeFile(
  `${sitePackages}/minify_python.py`,
  readFileSync(path.join(REPO, "npm/minify_python.py")),
);
pyodide.runPython(readFileSync(path.join(DOCS, "demo_python.py"), "utf8"));
const WORKER = `${sitePackages}/demo_worker.py`;
pyodide.FS.writeFile(WORKER, readFileSync(path.join(DOCS, "demo_worker.py")));

// The checkout is copied rather than mounted, so the build reads no
// __pycache__ or compiled module, and writes nothing into it. The command line
// and the language server stay out: the demo runs djLint through its API.
const LEFT_OUT =
  /__pycache__|\.(pyc|pyd|so)$|\b(__main__|_cli|github_output|sarif_output|server)\.py$/u;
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
  if (!entry.isFile() || LEFT_OUT.test(relative)) {
    continue;
  }
  const target = `${BUILD}/${relative.replaceAll("\\", "/")}`;
  pyodide.FS.mkdirTree(path.posix.dirname(target));
  pyodide.FS.writeFile(target, readFileSync(path.join(REPO, relative)));
}

const wheelPath = String(
  await pyodide.runPythonAsync(`
import os

import micropip

await micropip.install("hatchling")
from hatchling.build import build_wheel

os.chdir("${BUILD}")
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
pyodide.runPython(`bundle(${JSON.stringify(wheels)}, "${WORKER}", "/packages.zip")`);
// The archive's name leaves the patterns out: they come out in another order in every build, and
// the ones a browser already has work just as well.
const packagesHash = sha256(pyodide.FS.readFile("/packages.zip"));
const demoCheck = readFileSync(path.join(DOCS, "demo_check.py"), "utf8");
pyodide.runPython(demoCheck);
pyodide.runPython('add_patterns("/packages.zip")');

// The standard library of the npm package's Pyodide, cut down.
const kept = /** @type {string[]} */ (
  JSON.parse(
    String(pyodide.runPython(`import json; json.dumps(trim(${boot}, "${WORKER}", "/stdlib.zip"))`)),
  )
);

rmSync(OUT, { recursive: true, force: true });
const core = path.join(OUT, CORE);
mkdirSync(core, { recursive: true });
for (const file of ["pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm"]) {
  copyFileSync(path.join(DOCS, "node_modules/pyodide", file), path.join(core, file));
}

/**
 * Writes an archive into public/static/py/, named after its content.
 * @param {string} file - The archive, in the Pyodide above.
 * @param {string} name - Its name, which the hash goes after.
 * @param {string} [hash] - The hash, if not of the whole archive.
 * @returns {string} Where it went.
 */
function publish(file, name, hash) {
  const data = pyodide.FS.readFile(file);
  const published = path.join(OUT, `${name}.${(hash ?? sha256(data)).slice(0, 16)}.zip`);
  writeFileSync(published, data);
  return published;
}
const packagesPath = publish("/packages.zip", "packages", packagesHash);
const stdlibPath = publish("/stdlib.zip", "python_stdlib");

// What the demo does, on what the site serves.
const check = await loadPyodide({
  indexURL: core,
  lockFileContents: { info, packages: {} },
  stdLibURL: stdlibPath,
});
// A Uint8Array: Pyodide takes no Node Buffer.
check.unpackArchive(new Uint8Array(readFileSync(packagesPath)), "zip", {
  extractDir: sitePackages,
});
check.runPython("import importlib; importlib.invalidate_caches()");
check.runPython(demoCheck);
if (check.runPython("from djlint.patterns import _unsaved; len(_unsaved)") !== 0) {
  throw new Error("the demo compiled patterns that its archive should come with");
}

// What the page needs to know.
const [, djlintVersion] = path.posix.basename(wheelPath).split("-");
const sha = commit();
mkdirSync(path.dirname(MANIFEST), { recursive: true });
writeFileSync(
  MANIFEST,
  JSON.stringify({
    packages: `/static/py/${path.basename(packagesPath)}`,
    stdlib: `/static/py/${path.basename(stdlibPath)}`,
    version: sha ? `${djlintVersion}+g${sha}` : djlintVersion,
  }),
);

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
