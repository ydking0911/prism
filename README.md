![PRISM](docs/assets/hero.svg)

# PRISM

**One Source, Many Lenses.** 같은 운영 데이터에서 읽는 사람의 목적에 맞는 문서를 동시에 만드는 멀티 에이전트.

## 배경

서비스 장애가 한 건 나면 같은 사실을 두고 여러 사람이 각자 다른 문서를 쓴다.

| 받는 사람 | 필요한 것 | 현재 방식 |
|---|---|---|
| 개발자 | 원인 후보, 근거 로그, 관련 커밋 | 로그와 배포 이력을 직접 조회 |
| 운영자 | 조치 순서, 영향받은 자원 | 런북을 찾아 상황에 맞게 해석 |
| CS | 고객 안내문 (쉬운 말, 내부 정보 제외) | 운영자에게 물어본 뒤 직접 작성 |
| 경영진 | 영향, SLA, 복구 예상 시각 3줄 | 위 내용을 다시 요약 |

이 과정에서 같은 내용을 여러 번 다시 쓰게 되고, 다시 쓸 때마다 장애 시작 시각이나 영향 범위 같은 사실이 문서마다 조금씩 달라진다.

## 동작 방식

1. **사실 확정.** 로그, 티켓, 런북, 고객 문의, 배포 이력에서 사실을 뽑아 한 곳(Fact Ledger)에 모은다. 출처끼리 값이 다르면 표시하고 규칙에 따라 하나로 정한다.
2. **목적별 문서 동시 생성.** 개발자용, 운영자용, CS용, 경영진용 문서 네 개를 같은 사실 묶음에서 함께 만든다.
3. **문장별 근거 표시.** 문장마다 근거가 된 사실을 표시한다. 숫자는 AI가 쓰지 않고 확정된 값을 프로그램이 채우므로 네 문서의 숫자가 항상 같다.

### 예시

사실 하나가 문서에 따라 다르게 표현된다.

| 문서 | 문장 |
|---|---|
| 개발자 | 14:02부터 14:41까지 로그인 API 요청의 18%가 5xx로 실패했습니다. |
| CS | 14:02부터 일부 고객님의 로그인이 원활하지 않았습니다. |
| 경영진 | 로그인 장애 39분, 영향 18%. |

18%는 내부용 값이라 CS 문서를 만드는 단계에 전달되지 않는다.

## 아키텍처

![PRISM 아키텍처](docs/assets/architecture.svg)

| 영역 | 역할 |
|---|---|
| 원천 데이터 (노란색) | 로그·알람, 티켓, 런북·위키, 고객 문의, 커밋·배포 이력 |
| 수집과 Fact Ledger (초록색) | 목적과 무관한 사실 추출, 사실과 값별 공개 등급 부여, 출처 간 불일치 감지 |
| 렌즈 파이프라인 (보라색) | 렌즈 4개 병렬 실행. 허용된 사실 선택, 문장 생성, 숫자 채움과 마스킹, 문장별 검사. 근거가 부족하면 범위를 넓혀 1회 재검색 |
| 화면 (파란색) | 검사를 통과한 문장만 표시. 패널 4개 동시 출력, 문장과 근거 사실의 연결 표시 |
| 공통 (회색) | AI 모델 호출 모듈 1개, 데이터베이스 1개, 교체 가능한 주제 팩 |

## 용어

| 용어 | 뜻 |
|---|---|
| Fact | 확정된 사실 하나. 설명 문장, 값(시각, 비율 등), 출처로 구성 |
| Fact Ledger | Fact 저장소. 모든 문서가 여기서만 사실을 가져옴 |
| 렌즈 (Lens) | 문서 하나를 만드는 설정 파일. 읽는 사람, 내릴 결정, 시점, 형식을 지정 |
| 공개 등급 | 사실과 값을 볼 수 있는 범위. `public < cs < internal` |
| 슬롯 | 문장에서 숫자가 들어갈 자리. AI는 자리만 표시하고 값은 프로그램이 채움 |
| 주제 팩 | 원천 데이터, 렌즈, Fact 유형의 묶음. 팩을 바꾸면 다른 업무에 적용 가능 |

## 기술 구성

| 영역 | 선택 |
|---|---|
| 백엔드 | Python, FastAPI, SSE |
| 데이터베이스 | PostgreSQL + pgvector |
| 임베딩 | Cohere Embed API |
| 프론트엔드 | Next.js, Tailwind, shadcn/ui |
| 실행 | docker compose |

## 문서

| 문서 | 내용 |
|---|---|
| [docs/planning/PRISM_세부기획서_v0.3.md](docs/planning/PRISM_세부기획서_v0.3.md) | 배경, 설계, 의사결정 D1~D10과 트레이드오프 |
| [docs/WBS.md](docs/WBS.md) | 작업 분해, 일정, 마일스톤, 컷 라인 |
| [docs/CONVENTIONS.md](docs/CONVENTIONS.md) | 작업 규칙, 실행 환경, DB·인터페이스·레이어 원칙 |
| [docs/architecture.md](docs/architecture.md) | 구성 요소, 수집과 렌즈 실행 순서, 문장 처리 |
| [docs/api-contract.md](docs/api-contract.md) | REST 엔드포인트, SSE 이벤트, Mock fixture 형식 |
| [docs/db-schema.md](docs/db-schema.md) | 테이블 정의 |
| [topic_packs/incident/](topic_packs/incident/) | 장애 대응 주제 팩: Fact 스키마, 렌즈 4종, Mock fixture |
| [docs/adr/README.md](docs/adr/README.md) | 설계 결정 기록의 기준과 양식 |

## 실행 방법

Docker만 있으면 된다. 저장소 루트에서 실행한다.

```bash
cp .env.example .env
```

```bash
docker compose up --build
```

API가 뜨면 `http://127.0.0.1:8000/api/health` 가 `{"status":"ok","contract_version":"0.0.1"}` 을 돌려준다. DB 마이그레이션은 API 컨테이너가 뜰 때 적용된다.

| 할 일 | 명령 |
|---|---|
| 테스트 | `docker compose run --rm api pytest` |
| 린트 | `docker compose run --rm api ruff check` |
| 포맷 확인 | `docker compose run --rm api ruff format --check` |
| 원천 데이터 수집 | `docker compose run --rm api prism-ingest incident` |
| Fact 추출 | `docker compose run --rm api prism-extract incident` |
| 렌즈별 사실 선택 확인 | `docker compose run --rm api prism-select incident` |
| 코드나 의존성을 바꾼 뒤 다시 띄우기 | `docker compose up --build` |
| DB를 비우고 처음부터 | `docker compose down -v` |

수집은 `topic_packs/incident/data/` 의 원천 데이터를 chunk로 저장한다. `.env` 의 `EMBEDDING_API_KEY` 가 비어 있으면 임베딩만 건너뛴다. Fact 추출은 수집된 chunk를 Claude에 넘겨 Fact를 만들고, 장애 ID를 덧붙이면 그 장애만 추출한다. `LLM_API_KEY` 가 비어 있으면 실행되지 않는다. 사실 선택 확인은 추출된 Fact에서 렌즈마다 무엇이 들어가는지와 렌즈 사이의 겹침률을 보여 준다. 데이터 형식과 추출·선택 규칙은 [docs/architecture.md](docs/architecture.md)에 있다.

PR을 올리면 GitHub Actions가 위의 린트, 포맷 확인, 테스트와 health 확인을 같은 compose로 돌린다(`.github/workflows/ci.yml`).

소스는 이미지에 복사되므로 코드를 바꾸면 이미지를 다시 빌드해야 반영된다. 의존성 추가와 마이그레이션 작성 방법은 [docs/CONVENTIONS.md](docs/CONVENTIONS.md) 3절과 6절에 있다.
