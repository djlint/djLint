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

The site serves everything the demo downloads itself. Before the site is built, `demo-lock.mjs` builds a wheel of djLint from this checkout, resolves its dependencies with `micropip` in Node and downloads their wheels. `demo_python.py` packs all the wheels into one archive, `packages.zip`, leaving out the test suites some of them ship, and the demo unpacks it into site-packages: one request instead of a lock file and a wheel per package, and brotli compresses the archive better than the wheels one by one. It goes into `public/static/py/` with Pyodide from the npm package and Pyodide's standard library, cut down by `demo_python.py` to what djLint and Pyodide can import, about half of its modules. `demo_python.py` also minifies that library and the packages with python-minifier, which drops comments, docstrings and layout and keeps names; the library ends up at about a third of its size. `demo-lock.mjs` then loads all of it into a second Pyodide, as the browser does, and formats and lints a template with every profile, so a module those runs need fails the build if it's left out or raises once minified. The output itself isn't compared with anything. Last, it writes a copy of each file compressed with brotli at its highest level, and `worker.ts`, the site's Worker, which Cloudflare runs for `/static/py/*` only, sends that copy instead to a browser that takes brotli, with `no-transform` so Cloudflare doesn't recompress it with zstd. Any other browser gets the file, compressed on the fly by Cloudflare. The archives are stored rather than deflated, so brotli compresses them whole. An integration in `astro.config.mjs` runs `demo-lock.mjs` when Astro starts, so `npm run build` and `npm start` both have it; neither runs the Worker, so locally the files go out as they are.

When the page is opened, a web worker starts downloading `packages.zip`, meanwhile loads Pyodide with that standard library, then unpacks the archive into site-packages (see `public/static/js/worker.js`). The demo runs the djLint of the commit the site was built from, and shows that commit next to the version.

The editors are there from the start. Until the worker says it's ready, the output's first line says djLint is loading.
