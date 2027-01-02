---
title: "Linter a formátovač šablon Chameleon"
description: "djLint lintuje a formátuje šablony Chameleon a šablony stránek Zope a Plone. Nastavte profil chameleon, aby jim pravidla i formátování odpovídaly."
sidebar:
  label: "Chameleon"
---

djLint lintuje a formátuje šablony Chameleon a šablony stránek Zope a Plone. Nastavte profil `chameleon`, aby jim pravidla i formátování odpovídaly.

**[Co je Chameleon?](https://chameleon.readthedocs.io/)**

V profilu chameleon linter čte příkazy TAL, METAL a i18n a mlčí tam, kde některý z nich rozhoduje: `<img>` s atributem `alt` v `tal:attributes` se nehlásí a po makru nebo části stránky se nechce `<title>`. Řádky uvnitř prvku, jako je `tal:block` nebo `metal:slot`, se odsazují jako každý jiný blok. Kód ve výrazu `${}`, blok `<?python ?>` a hodnoty příkazů zůstávají tak, jak jsou napsané, stejně jako script nebo style se syntaxí Chameleonu při `--format-js` nebo `--format-css`.

Ve složce djLint hledá soubory `.html`. Pokud vaše šablony končí na `.pt`, uveďte to ve volbě [`extension`](/cs/docs/configuration/#extension).

## Z příkazového řádku

```bash
djlint /path/to/templates --profile=chameleon --extension=pt
```

## V konfiguračním souboru

Nastavte djLint v souboru `pyproject.toml`, `djlint.toml` / `.djlint.toml` nebo `.djlintrc` svého projektu.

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
