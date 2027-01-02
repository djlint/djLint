---
title: "Linter und Formatter für Chameleon-Templates"
description: "djLint lintet und formatiert Chameleon-Templates und die Page Templates von Zope und Plone. Setzen Sie das Profil chameleon, damit Regeln und Formatierung zu ihnen passen."
sidebar:
  label: "Chameleon"
---

djLint lintet und formatiert Chameleon-Templates und die Page Templates von Zope und Plone. Setzen Sie das Profil `chameleon`, damit Regeln und Formatierung zu ihnen passen.

**[Was ist Chameleon?](https://chameleon.readthedocs.io/)**

Mit dem Profil chameleon liest der Linter die Anweisungen von TAL, METAL und i18n und schweigt, wo eine davon entscheidet: Ein `<img>`, dessen `alt` in `tal:attributes` steht, wird nicht gemeldet, und von einem Makro oder einem Teil einer Seite wird kein `<title>` verlangt. Die Zeilen in einem Element wie `tal:block` oder `metal:slot` werden wie jeder andere Block eingerückt. Der Code in einem `${}`-Ausdruck, ein `<?python ?>`-Block und die Werte der Anweisungen bleiben so, wie sie geschrieben sind, ebenso ein script oder style mit Chameleon-Syntax bei `--format-js` oder `--format-css`.

In einem Ordner sucht djLint nach `.html`-Dateien. Wenn Ihre Templates auf `.pt` enden, geben Sie das mit der Option [`extension`](/de/docs/configuration/#extension) an.

## Über die Befehlszeile

```bash
djlint /path/to/templates --profile=chameleon --extension=pt
```

## In einer Konfigurationsdatei

Konfigurieren Sie djLint in der Datei `pyproject.toml`, `djlint.toml` / `.djlint.toml` oder `.djlintrc` Ihres Projekts.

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
