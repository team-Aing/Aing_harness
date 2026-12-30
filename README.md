# aing_harness

**저장소를 고르면, 그 저장소에 맞는 코딩 에이전트 설정을 PR 하나로 보내 줍니다.**

GitHub 저장소를 디렉터리 단위로 분석해 Claude Code와 Codex용 스킬, 에이전트, 훅, 규칙을 추천합니다. `frontend/`에는 웹 규칙을, `ml/`에는 학습 규칙을 따로 적용할 수 있습니다.

> **상태:** 로그인부터 PR 생성까지 웹에서 동작합니다. 데모 서버로 확인했고, 실제 GitHub 연결은 아직 확인하지 않았습니다. 카탈로그 72종은 구조와 훅 동작을 테스트했고, 실제 에이전트에서 써 보는 확인은 남았습니다.

## 동작 흐름

```mermaid
flowchart LR
  A[저장소 선택] --> B[디렉터리별 스택 분석] --> C[근거와 함께 추천] --> D[파일 단위 미리보기] --> E[PR 하나 생성]
```

## 핵심 설계

| 특징 | 내용 |
| --- | --- |
| 디렉터리별 감지 | 모노레포에서도 웹과 AI 학습 코드를 구분합니다 |
| AI 개발 지원 | 데이터 누수 점검, 학습 진단, RAG, 모델 서빙 등 AI용 항목 14종을 제공합니다 |
| 근거 있는 추천 | 어떤 파일을 보고 추천했는지 보여 줍니다 |
| 안전한 적용 | 기존 파일을 말없이 덮어쓰지 않고, 대상 저장소의 코드를 실행하지 않습니다 |
| 효과 측정 | 하네스가 있을 때와 없을 때를 비교하고, 나쁜 결과도 보고서에 남길 예정입니다 |

카탈로그는 총 72종입니다. 기본 55종에 풀스택 3종과 AI 14종을 더한 수입니다.

## 웹 실행

GitHub App 없이 샘플 저장소로 전체 흐름을 눌러 볼 수 있습니다. 터미널 두 개에서 실행한 뒤 http://localhost:3000 을 엽니다.

```bash
uv sync
uv run python tests/demo/server.py
```

```bash
cd apps/web && npm ci && npm run dev
```

실제 저장소에 연결하려면 [실행과 GitHub 연결](docs/setup.md)을 따라 GitHub App을 등록합니다.

## 분석기 실행

로컬에 클론한 저장소를 분석해 JSON으로 출력합니다. 커밋된 내용만 읽습니다.

```bash
uv sync
uv run aing-analyze ../my-repo
```

저장소 10개에서 처음 측정한 정밀도는 98.4%, 재현율은 96.9%입니다. [측정 방법과 한계](evals/analyzer/RESULTS.md)를 함께 확인하세요.

## 문서

- [설계 명세](spec.md)
- [실행과 GitHub 연결](docs/setup.md)
- [개발 로드맵](docs/roadmap.md)
- [명세 변경 제안](docs/spec-change-proposal.md)
- 구현 계획: [M1 분석기](docs/plans/M1-analyzer-cli.md), [M2~M6 웹 흐름](docs/plans/M2-M6-web-vertical.md), [M3~M4 카탈로그](docs/plans/M3-M4-catalog.md)

## 참고

기능 구성은 School-of-Company의 하네스 서비스를 참고했습니다. 코드와 카탈로그 문구는 직접 작성합니다.
