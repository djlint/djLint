# djLint Docs

The docs are built with [Astro Starlight](https://starlight.astro.build).

## Running the docs website locally

1. Change into the docs dir: `cd docs`
2. Install node deps: `npm install --ignore-scripts`
3. Start the dev server: `npm start`

`npm run build` writes the static site to `dist/`. `npm test` then checks it in Chromium with the tests in `tests/` (install the browser once with `npx playwright install --only-shell chromium`).

## Where things are

- `src/content/docs/` holds the pages as Markdown, English at the root and a folder per translation (`zh/`, `ja/`, `es/`, `pt-br/`, `ru/`, `ko/`, `fr/`, `de/`, `zh-tw/`, `it/`, `pl/`, `cs/`, `tr/`). A page missing from a translation falls back to the English one.
- `src/content/i18n/` holds the strings the custom components use; Starlight translates its own interface.
- `src/data/configuration.json` lists every option shown on the configuration page, and `src/data/cli-help.txt` is the `djlint --help` output the getting started page shows. Both are checked against djLint by the tests.
- The changelog page shows the repository's `CHANGELOG.md`.
- `src/components/` holds the home page, the configuration options, the online demo and the header with the section links.

## How the demo works

The demo is running python as a webworker in web assembly from [pyodide](https://pyodide.org/en/stable/index.html).

The site serves everything the demo downloads itself. Before the site is built, `demo-lock.mjs` builds a wheel of djLint from this checkout, resolves its dependencies with `micropip` in Node and downloads their wheels. `demo_python.py` packs all the wheels and `demo_worker.py`, the module the demo runs djLint with, into one archive, `packages.<hash>.zip`, leaving out the test suites some of them ship and djLint's command line and language server, and the demo unpacks it into site-packages: one request instead of a lock file and a wheel per package, and brotli compresses the archive better than the wheels one by one. The archive also has the regular expressions that djLint compiles with every profile and option of the demo, already compiled, which halves the time djLint takes to start there. The archive's name depends on which patterns it has, but not on what regex compiled them to, as part of that comes out in another order in every build. It goes into `public/static/py/` with Pyodide from the npm package and Pyodide's standard library, cut down by `demo_python.py` to what djLint and Pyodide can import, about half of its modules. `demo_python.py` also minifies that library and the packages with `npm/minify_python.py`, which drops comments, docstrings and most of the indentation and keeps every line where it was, so a traceback in the browser's console still has the right line numbers; the library ends up at about a third of its size. `demo-lock.mjs` then loads all of it into a second Pyodide, as the browser does, and runs `demo_check.py`, which formats and lints a template with every profile and with every rule on, so a module those runs need fails the build if it's left out or raises once minified. The output itself isn't compared with anything. Last, it writes a copy of each file compressed with brotli at its highest level, and `worker.ts`, the site's Worker, which Cloudflare runs for `/static/py/*` only (but `pyodide.mjs`, too small for it to matter), sends that copy instead to a browser that takes brotli, with `no-transform` so Cloudflare doesn't recompress it with zstd. Any other browser gets the file, compressed on the fly by Cloudflare. The archives are stored rather than deflated, so brotli compresses them whole. Pyodide sits in a folder named after its version and the archives are named after their content, so browsers keep everything under `/static/py/` for a year and a return visit downloads none of it again and runs no Worker. The commit stays out of the wheel, so the archive changes only with djLint and its packages. An integration in `astro.config.mjs` runs `demo-lock.mjs` when Astro starts, and hands the archives' names and the version to the page as `import.meta.env.DEMO`, so `npm run build` and `npm start` both have it; neither runs the Worker, so locally the files go out as they are.

When the page is opened, it starts a web worker with the archives' names in its URL. The worker loads Pyodide with that standard library while it downloads the packages, then unpacks them into site-packages and imports `demo_worker.run` (see `public/static/js/worker.js`). The demo runs the djLint of the commit the site was built from, and shows that commit next to the version.

The editors are there from the start. Until the worker says it's ready, the output's first line says djLint is loading.
