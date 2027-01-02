---
title: "Linter y formateador de plantillas de Chameleon"
description: "djLint analiza y formatea plantillas de Chameleon y las plantillas de página de Zope y Plone. Usa el perfil chameleon para que las reglas y el formato se ajusten a ellas."
sidebar:
  label: "Chameleon"
---

djLint analiza y formatea plantillas de Chameleon y las plantillas de página de Zope y Plone. Usa el perfil `chameleon` para que las reglas y el formato se ajusten a ellas.

**[¿Qué es Chameleon?](https://chameleon.readthedocs.io/)**

Con el perfil chameleon, el linter lee las instrucciones de TAL, METAL e i18n y calla donde una de ellas decide: un `<img>` con su `alt` en `tal:attributes` no se señala, y a una macro o a una parte de una página no se le pide un `<title>`. Las líneas dentro de un elemento como `tal:block` o `metal:slot` se indentan como cualquier otro bloque. El código de una expresión `${}`, un bloque `<?python ?>` y los valores de las instrucciones se quedan tal como se escribieron, igual que un script o style que contiene sintaxis de Chameleon con `--format-js` o `--format-css`.

En una carpeta, djLint busca archivos `.html`. Si tus plantillas terminan en `.pt`, indícalo con la opción [`extension`](/es/docs/configuration/#extension).

## Desde la línea de comandos

```bash
djlint /path/to/templates --profile=chameleon --extension=pt
```

## En un archivo de configuración

Configura djLint en el archivo `pyproject.toml`, `djlint.toml` / `.djlint.toml` o `.djlintrc` de tu proyecto.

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
