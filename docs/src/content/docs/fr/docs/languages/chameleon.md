---
title: "Linter et formateur de templates Chameleon"
description: "djLint linte et formate les templates Chameleon et les modèles de page de Zope et Plone. Utilisez le profil chameleon pour adapter les règles et le formatage à ces templates."
sidebar:
  label: "Chameleon"
---

djLint linte et formate les templates Chameleon et les modèles de page de Zope et Plone. Utilisez le profil `chameleon` pour adapter les règles et le formatage à ces templates.

**[Qu'est-ce que Chameleon ?](https://chameleon.readthedocs.io/)**

Avec le profil chameleon, le linter lit les instructions TAL, METAL et i18n et se tait là où l'une d'elles décide : un `<img>` dont le `alt` est dans `tal:attributes` n'est pas signalé, et aucun `<title>` n'est demandé à une macro ou à une partie de page. Les lignes d'un élément comme `tal:block` ou `metal:slot` sont indentées comme n'importe quel autre bloc. Le code d'une expression `${}`, un bloc `<?python ?>` et les valeurs des instructions restent tels qu'ils sont écrits, tout comme un script ou un style qui contient de la syntaxe Chameleon avec `--format-js` ou `--format-css`.

Dans un dossier, djLint cherche les fichiers `.html`. Si vos templates se terminent par `.pt`, indiquez-le avec l'option [`extension`](/fr/docs/configuration/#extension).

## En ligne de commande

```bash
djlint /path/to/templates --profile=chameleon --extension=pt
```

## Dans un fichier de configuration

Configurez djLint dans le fichier `pyproject.toml`, `djlint.toml` / `.djlint.toml` ou `.djlintrc` de votre projet.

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
