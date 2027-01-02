---
title: "Chameleon 템플릿 린터 및 포맷터"
description: "djLint는 Chameleon 템플릿과 Zope, Plone의 페이지 템플릿을 린트하고 포맷합니다. 규칙과 포맷이 템플릿에 맞도록 chameleon 프로필을 설정하세요."
sidebar:
  label: "Chameleon"
---

djLint는 Chameleon 템플릿과 Zope, Plone의 페이지 템플릿을 린트하고 포맷합니다. 규칙과 포맷이 템플릿에 맞도록 `chameleon` 프로필을 설정하세요.

**[Chameleon란?](https://chameleon.readthedocs.io/)**

chameleon 프로필에서는 린터가 TAL, METAL, i18n 문을 읽고, 그중 하나가 결과를 정하는 곳에서는 보고하지 않습니다. `alt`가 `tal:attributes`에 있는 `<img>`는 보고하지 않고, 매크로나 페이지의 일부에는 `<title>`을 요구하지 않습니다. `tal:block`이나 `metal:slot` 같은 요소 안의 줄은 다른 블록처럼 들여씁니다. `${}` 표현식의 코드, `<?python ?>` 블록, 문의 값은 쓴 그대로 두며, `--format-js`나 `--format-css`를 써도 Chameleon 구문이 든 script나 style은 그대로 둡니다.

폴더에서는 djLint가 `.html` 파일을 찾습니다. 템플릿의 확장자가 `.pt`라면 [`extension`](/ko/docs/configuration/#extension) 옵션으로 알려 주세요.

## 명령줄 사용

```bash
djlint /path/to/templates --profile=chameleon --extension=pt
```

## 구성 파일에서

프로젝트의 `pyproject.toml`, `djlint.toml` / `.djlint.toml`, `.djlintrc` 파일 중 하나에서 djLint를 구성합니다.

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
