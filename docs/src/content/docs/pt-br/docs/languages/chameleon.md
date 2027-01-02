---
title: "Linter e formatador de templates Chameleon"
description: "O djLint faz o lint e formata templates Chameleon e os templates de página do Zope e do Plone. Defina o perfil chameleon para que as regras e a formatação se ajustem a eles."
sidebar:
  label: "Chameleon"
---

O djLint faz o lint e formata templates Chameleon e os templates de página do Zope e do Plone. Defina o perfil `chameleon` para que as regras e a formatação se ajustem a eles.

**[O que é Chameleon?](https://chameleon.readthedocs.io/)**

Com o perfil chameleon, o linter lê as instruções TAL, METAL e i18n e fica em silêncio onde uma delas decide: um `<img>` com o `alt` em `tal:attributes` não é apontado, e não se exige um `<title>` de uma macro ou de uma parte de página. As linhas dentro de um elemento como `tal:block` ou `metal:slot` são indentadas como qualquer outro bloco. O código de uma expressão `${}`, um bloco `<?python ?>` e os valores das instruções ficam como foram escritos, assim como um script ou style que contém sintaxe do Chameleon com `--format-js` ou `--format-css`.

Em uma pasta, o djLint procura arquivos `.html`. Se os seus templates terminam em `.pt`, informe isso com a opção [`extension`](/pt-br/docs/configuration/#extension).

## Usando a linha de comando

```bash
djlint /path/to/templates --profile=chameleon --extension=pt
```

## Em um arquivo de configuração

Configure o djLint no arquivo `pyproject.toml`, `djlint.toml` / `.djlint.toml` ou `.djlintrc` do seu projeto.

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
