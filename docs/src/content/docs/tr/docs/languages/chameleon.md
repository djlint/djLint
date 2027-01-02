---
title: "Chameleon Şablonları için Linter ve Biçimlendirici"
description: "djLint, Chameleon şablonlarını ve Zope ile Plone'un sayfa şablonlarını denetler ve biçimlendirir. Kuralların ve biçimlendirmenin bu şablonlara uyması için chameleon profilini ayarlayın."
sidebar:
  label: "Chameleon"
---

djLint, Chameleon şablonlarını ve Zope ile Plone'un sayfa şablonlarını denetler ve biçimlendirir. Kuralların ve biçimlendirmenin bu şablonlara uyması için `chameleon` profilini ayarlayın.

**[Chameleon nedir?](https://chameleon.readthedocs.io/)**

chameleon profilinde linter TAL, METAL ve i18n deyimlerini okur ve sonucu bunlardan birinin belirlediği yerde susar: `alt` özniteliği `tal:attributes` içinde olan bir `<img>` bildirilmez, bir makrodan ya da sayfanın bir parçasından `<title>` istenmez. `tal:block` veya `metal:slot` gibi bir öğenin içindeki satırlar diğer bloklar gibi girintilenir. Bir `${}` ifadesindeki kod, bir `<?python ?>` bloğu ve deyimlerin değerleri yazıldığı gibi kalır; `--format-js` veya `--format-css` ile Chameleon sözdizimi içeren bir script ya da style da olduğu gibi bırakılır.

djLint bir klasörde `.html` dosyalarını arar. Şablonlarınızın uzantısı `.pt` ise bunu [`extension`](/tr/docs/configuration/#extension) seçeneğiyle belirtin.

## Komut satırını kullanma

```bash
djlint /path/to/templates --profile=chameleon --extension=pt
```

## Yapılandırma dosyasında

djLint'i projenizin `pyproject.toml`, `djlint.toml` / `.djlint.toml` ya da `.djlintrc` dosyasında yapılandırın.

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
