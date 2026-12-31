<p align="center">
  <a href="https://aing-harness.https.gsmsv.site"><img src="docs/images/banner.png" alt="AI Harness. 저장소를 고르면 폴더마다 맞는 코딩 에이전트 설정을 PR 하나로 보내 줍니다."></a>
</p>

<p align="center">
  <a href="https://github.com/team-Aing/Aing_harness/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/team-Aing/Aing_harness/ci.yml?branch=main&style=for-the-badge&label=CI&labelColor=17191f&color=3b62f6" alt="CI 상태"></a>
  <img src="https://img.shields.io/badge/catalog-77-3b62f6?style=for-the-badge&labelColor=17191f" alt="카탈로그 77종">
  <img src="https://img.shields.io/badge/Python-FastAPI-8a55f5?style=for-the-badge&labelColor=17191f&logo=fastapi&logoColor=white" alt="Python, FastAPI">
  <img src="https://img.shields.io/badge/Next.js-TypeScript-8a55f5?style=for-the-badge&labelColor=17191f&logo=nextdotjs&logoColor=white" alt="Next.js, TypeScript">
</p>

<p align="center">
  <b><a href="https://aing-harness.https.gsmsv.site">사이트 열기</a></b> &nbsp;&nbsp;
  <a href="#직접-실행하기">직접 실행하기</a> &nbsp;&nbsp;
  <a href="#카탈로그-77종">카탈로그</a> &nbsp;&nbsp;
  <a href="spec.md">설계 명세</a>
</p>

<br>

웹 코드와 AI 학습 코드가 한 저장소에 있으면 에이전트에게 필요한 설정도 폴더마다 다릅니다. AI Harness는 저장소를 폴더 단위로 분석해 `frontend/`에는 웹 스킬을, `ml/`에는 학습 스킬을 추천합니다. 고른 항목은 **Claude Code, Codex, Antigravity** 형식에 맞춰 PR 하나로 보냅니다.

![추천 항목을 고르는 화면. 스킬마다 적용할 폴더와 추천 근거가 보인다.](docs/images/recommend.png)

## 이렇게 동작해요

```mermaid
flowchart LR
  A([저장소 선택]) --> B[폴더별 분석] --> C[근거와 함께 추천] --> D[파일별 미리보기] --> E([PR 하나])
  style A fill:#17191f,stroke:#434855,color:#ececf1
  style B fill:#1f2a52,stroke:#3b62f6,color:#ececf1
  style C fill:#1f2a52,stroke:#3b62f6,color:#ececf1
  style D fill:#1f2a52,stroke:#3b62f6,color:#ececf1
  style E fill:#3b62f6,stroke:#3b62f6,color:#ffffff
```

<table>
  <tr>
    <td width="50%"><img src="docs/images/detect.png" alt="폴더마다 찾은 기술 스택을 보여 주는 화면"></td>
    <td width="50%"><img src="docs/images/preview.png" alt="기존 파일과 겹치는 부분을 보여 주는 미리보기 화면"></td>
  </tr>
  <tr>
    <td valign="top"><b>폴더마다 따로 봐요</b><br>폴더별 기술 스택을 찾고, 어떤 파일을 보고 판단했는지 함께 보여 줍니다.</td>
    <td valign="top"><b>말없이 덮어쓰지 않아요</b><br>이미 있는 파일과 겹치면 차이를 보여 주고, 어떻게 할지 고르기 전에는 PR을 만들지 않습니다.</td>
  </tr>
</table>

대상 저장소의 코드는 실행하지 않고 읽기만 합니다.

## 카탈로그 77종

| 종류 | 개수 | 하는 일 | 예시 |
| --- | :---: | --- | --- |
| 스킬 | 45 | 작업 방법을 알려 줘요 | `nextjs-arch` `pytorch-training` `rag-pipeline` `vision-inference` |
| 에이전트 | 10 | 한 가지 일을 맡아요 | `leakage-checker` `training-diagnoser` `silent-failure-hunter` |
| 훅 | 15 | 실수를 자동으로 막거나 검사해요 | `secret-guard` `weight-guard` `notebook-clean` |
| 규칙 | 7 | 늘 지킬 기준을 정해요 | `ml-experiment` `test-policy` `openapi` |

이 가운데 15종은 데이터 점검, 학습, 평가, 배포까지 AI 개발에 맞춘 항목입니다.

<details>
<summary><b>도구별로 파일이 만들어지는 위치</b></summary>
<br>

| | Claude Code | Codex | Antigravity |
| --- | --- | --- | --- |
| 스킬 | `.claude/skills/` | `.agents/skills/` | `.agents/skills/` |
| 에이전트 | `.claude/agents/` | `.codex/agents/` | `.agents/agents/` |
| 훅 | `.claude/settings.json` | `.codex/hooks.json` | `.agents/hooks.json` |
| 규칙 | `.claude/rules/` | 지원하지 않음 | `.agents/rules/` |

</details>

## 직접 실행하기

GitHub App 없이도 샘플 저장소로 전체 흐름을 눌러 볼 수 있습니다. 터미널 두 개에서 실행한 뒤 http://localhost:3000 을 엽니다.

```bash
uv sync
uv run python tests/demo/server.py
```

```bash
cd apps/web && npm ci && npm run dev
```

실제 저장소에 연결하려면 [실행과 GitHub 연결](docs/setup.md)을 따라 GitHub App을 등록합니다.

<details>
<summary><b>터미널에서 분석기만 쓰기</b></summary>
<br>

로컬에 클론한 저장소를 분석해 JSON으로 출력합니다. 커밋된 내용만 읽습니다.

```bash
uv run aing-analyze ../my-repo
```

저장소 10개에서 처음 측정한 정밀도는 98.4%, 재현율은 96.9%입니다. 표본이 작으니 [측정 방법과 한계](evals/analyzer/RESULTS.md)를 함께 확인하세요.

</details>

## 구조

```text
apps/web              화면 (Next.js)
apps/api              API와 GitHub 로그인 (FastAPI)
packages/analyzer     폴더별 기술 스택 분석
packages/recommender  맞는 항목 추천
packages/pr_engine    도구별 파일 생성과 충돌 처리
catalog               항목 77종
```

## 지금 상태

| 확인한 것 | 아직 확인하지 못한 것 |
| --- | --- |
| 실제 사이트에서 로그인, 저장소 분석, 미리보기 | 실제 저장소에 PR 만들기 (데모 서버에서만 확인) |
| 카탈로그 구조와 훅 동작 테스트 (macOS, Linux, Windows) | 세 도구에서 항목을 직접 써 보는 확인 |

사이트의 카탈로그는 누구나 볼 수 있습니다. 저장소 연결은 아직 허용된 계정만 쓸 수 있습니다.

## 문서

[설계 명세](spec.md) / [실행과 GitHub 연결](docs/setup.md) / [개발 로드맵](docs/roadmap.md) / [명세 변경 제안](docs/spec-change-proposal.md) / [구현 계획](docs/plans)

기능 구성은 School-of-Company의 하네스 서비스를 참고했습니다. 코드와 카탈로그 문구는 직접 작성합니다.
