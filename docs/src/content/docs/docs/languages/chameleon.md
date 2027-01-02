---
title: "Chameleon template linter and formatter"
description: "djLint lints and formats Chameleon templates and the page templates of Zope and Plone. Set the chameleon profile so the rules and the formatting fit them."
sidebar:
  label: "Chameleon"
---

djLint lints and formats Chameleon templates and the page templates of Zope and Plone. Set the `chameleon` profile so the rules and the formatting fit them.

**[What is Chameleon?](https://chameleon.readthedocs.io/)**

With the chameleon profile, the linter reads the TAL, METAL and i18n statements and stays silent where one of them decides: an `<img>` with its `alt` in `tal:attributes` isn't reported, and a macro or a part of a page isn't asked for a `<title>`. The lines in an element such as `tal:block` or `metal:slot` are indented like any other block. The code in a `${}` expression, a `<?python ?>` block and the values of the statements stay as written, and so does a script or style that holds Chameleon syntax under `--format-js` or `--format-css`.

In a folder, djLint looks for `.html` files. If your templates end in `.pt`, say so with the [`extension`](/docs/configuration/#extension) option.

## Using the command line

```bash
djlint /path/to/templates --profile=chameleon --extension=pt
```

## In a config file

Configure djLint in your project's `pyproject.toml`, `djlint.toml` / `.djlint.toml`, or `.djlintrc` file.

```toml title="pyproject.toml"
[tool.djlint]
profile = "chameleon"
extension = "pt"
```

```toml title="djlint.toml / .djlint.toml"
profile = "chameleon"
extension = "pt"
```

```json title=".djlintrc"
{ "profile": "chameleon", "extension": "pt" }
```
