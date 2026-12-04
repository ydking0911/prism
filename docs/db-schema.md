# PRISM DB 스펙

| 항목 | 값 |
|---|---|
| 버전 | v0.1.1 |
| 최종 수정일 | 2026-12-03 |
| 코드 기준 | Alembic 리비전 `0002` |

PostgreSQL(pgvector) 하나에 두는 테이블의 정의다. 모든 테이블이 따르는 규칙은 [CONVENTIONS.md](CONVENTIONS.md) 6절, 이 문서의 양식과 버전 규칙은 8절에 있다.

## 공통

- 모든 테이블에 `created_at`, `updated_at` 이 있다. 타입은 `timestamptz`, `NOT NULL`, 기본값 `now()` 이다. 아래 표에서는 생략한다.
- NULL 열이 N이면 `NOT NULL` 이다.
- 필요한 확장: `vector`.
- 임베딩은 Cohere `embed-v5.0-pro` 의 1024차원 출력이다. 차원은 코드의 `EMBEDDING_DIMENSIONS` 와 같아야 하고, 바꾸면 마이그레이션과 재수집이 필요하다.

## incidents

장애 하나.

| 컬럼 | 타입 | NULL | 기본값 | 제약 | 설명 |
|---|---|---|---|---|---|
| incident_id | text | N | | PK | 장애 ID. 예: `INC-0123` |
| title | text | N | | | 장애 제목 |
| status | text | N | | `ck_incidents_status`: `ongoing`, `resolved` 중 하나 | 진행 상태 |
| started_at | timestamptz | N | | | 시작 시각. `impact_scope` Fact의 `start` 값과 같게 유지한다 |
| ended_at | timestamptz | Y | | | 종료 시각. `impact_scope` Fact의 `end` 값과 같게 유지한다. 진행 중인 장애는 값이 없어 NULL을 허용한다 |
| topic_pack | text | N | | | 주제 팩 이름. 예: `incident` |

## chunks

원천 데이터를 나눈 조각. Fact의 근거 원문이고 가중 하이브리드 검색의 대상이다.

| 컬럼 | 타입 | NULL | 기본값 | 제약 | 설명 |
|---|---|---|---|---|---|
| id | bigint | N | identity | PK | |
| incident_id | text | Y | | `fk_chunks_incidents` → incidents, `ON DELETE CASCADE` | 속한 장애. 런북처럼 여러 장애에 공통인 문서는 NULL |
| source_type | text | N | | `ck_chunks_source_type`: `log`, `alert`, `deploy`, `commit`, `ticket`, `runbook`, `voc` 중 하나 | 출처 종류 |
| source_ref | text | N | | `uq_chunks_source_ref` | 원문 위치. `<source_type>:<위치>` 형식 |
| content | text | N | | | 원문 |
| search_tokens | text | N | | | 키워드 검색용 한국어 토큰을 공백으로 이은 문자열 |
| occurred_at | timestamptz | Y | | | 원문이 가리키는 시각. 런북처럼 시각이 없는 문서는 NULL |
| visibility | text | N | 없음 | `ck_chunks_visibility`: `public`, `cs`, `internal` 중 하나 | 공개 등급. `fact_schema.yaml` 의 `source_visibility` 표로 정한다 |
| embedding | vector(1024) | Y | | | 원문의 임베딩. 임베딩 API 키 없이 수집하면 값이 없어 NULL을 허용한다. 키를 넣고 다시 수집하면 채워진다 |

인덱스: `ix_chunks_incident_id`, `ix_chunks_source_type`, `ix_chunks_embedding` (HNSW, `vector_cosine_ops`).

나눈 조각의 `source_ref` 는 원래 값 뒤에 `~1`, `~2` 가 붙는다. 다시 수집하면 `source_ref` 가 같은 행은 덮어쓰고, 같은 범위(장애 하나 또는 공통 문서)에서 원천 데이터에 없는 행은 지운다. 지워지는 chunk를 가리키던 `fact_sources` 행도 함께 지워진다.

## facts

Fact Ledger. 사실 하나가 행 하나다.

| 컬럼 | 타입 | NULL | 기본값 | 제약 | 설명 |
|---|---|---|---|---|---|
| fact_id | text | N | | PK | Fact ID. 예: `F-INC0123-07` |
| incident_id | text | N | | `fk_facts_incidents` → incidents, `ON DELETE CASCADE` | 속한 장애 |
| type | text | N | | | Fact 유형. 주제 팩의 `fact_schema.yaml` 이 정하므로 CHECK를 걸지 않고 저장 전에 코드에서 검증한다 |
| statement | text | N | | | 사실을 설명하는 문장. 숫자를 쓰지 않는다 |
| visibility | text | N | 없음 | `ck_facts_visibility`: `public`, `cs`, `internal` 중 하나 | Fact의 공개 등급 |
| fact_values | jsonb | N | | | 값 목록. API의 `values` 에 해당한다. `values` 가 SQL 예약어라 컬럼 이름만 다르다 |
| conflicts | jsonb | N | `'[]'` | | 출처 충돌 기록. 구조는 주제 팩과 무관하지만 Fact와 함께만 읽고 조건 검색에 쓰지 않아 별도 테이블로 나누지 않는다 |
| confidence | real | N | | `ck_facts_confidence`: 0 이상 1 이하 | 추출 신뢰도 |
| related_fact_ids | text[] | N | `'{}'` | | 관련 Fact의 ID. 경량 그래프 용도라 외래 키를 걸지 않는다 |

인덱스: `ix_facts_incident_id`, `ix_facts_type`.

`fact_values` 의 구조. 키는 값 이름이다.

| depth | 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|---|
| 1 | {key}.v | string \| number | Y | 확정값 |
| 1 | {key}.kind | string | Y | `time`, `duration`, `percent`, `count`, `id` 중 하나 |
| 1 | {key}.unit | string \| null | Y | `count` 의 단위 |
| 1 | {key}.visibility | string | Y | 값의 공개 등급. 기본값 없이 반드시 들어가야 하며 저장 전에 코드에서 검증한다 |

화면 표기(`display`)는 저장하지 않고 응답을 만들 때 `kind` 로 계산한다. API의 `conflicts[].display` 와 `conflicts[].source_type` 도 응답을 만들 때 계산한다.

`conflicts` 의 구조. 배열이고 원소 하나가 충돌 하나다.

| depth | 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|---|
| 1 | [].key | string | Y | 값 이름 |
| 1 | [].v | string \| number | Y | 채택되지 않은 값 |
| 1 | [].source_ref | string | Y | 채택되지 않은 값의 출처 |
| 1 | [].excerpt | string | Y | 채택되지 않은 값이 적힌 원문 |
| 1 | [].adopted_source_ref | string | Y | 확정값의 출처 |
| 1 | [].resolved_by | string | Y | 확정 방법. 현재는 `source_priority` 하나 |

## fact_sources

Fact와 근거 원문의 연결. Fact 하나에 원문이 여러 개일 수 있다.

| 컬럼 | 타입 | NULL | 기본값 | 제약 | 설명 |
|---|---|---|---|---|---|
| id | bigint | N | identity | PK | |
| fact_id | text | N | | `fk_fact_sources_facts` → facts, `ON DELETE CASCADE` | Fact |
| chunk_id | bigint | N | | `fk_fact_sources_chunks` → chunks(id), `ON DELETE CASCADE` | 근거 원문 |
| excerpt | text | N | | | 원문에서 근거가 되는 부분 |

제약: `uq_fact_sources_fact_id_chunk_id` (fact_id, chunk_id).

API의 `sources[].source_ref`, `sources[].source_type` 은 연결된 `chunks` 행에서 가져온다.

## lenses

렌즈 정의. 서버가 뜰 때 주제 팩의 `lenses/*.yaml` 을 읽어 넣고, Lens Studio로 추가한 렌즈도 여기에 저장한다.

| 컬럼 | 타입 | NULL | 기본값 | 제약 | 설명 |
|---|---|---|---|---|---|
| lens_id | text | N | | PK | 렌즈 ID |
| name | text | N | | | 패널 제목으로 쓰는 이름 |
| topic_pack | text | N | | | 주제 팩 이름 |
| is_default | boolean | N | | | 기본 세트 여부 |
| origin | text | N | | `ck_lenses_origin`: `pack`, `studio` 중 하나 | 정의가 온 곳 |
| sort_order | integer | N | | | 목록에서의 순서 |
| config | jsonb | N | | | 렌즈 설정 |

`config` 는 [api-contract.md](api-contract.md)의 Lens 객체에서 `lens_id`, `name`, `is_default`, `origin` 을 뺀 나머지(`axes`, `retrieval`, `facts`, `masking`, `output_schema`)이고 구조도 같다.

## 변경 이력

| 버전 | 날짜 | 이슈 | 변경 |
|---|---|---|---|
| v0.1.1 | 2026-12-03 | #7 | `chunks.embedding` (vector(1024), NULL 허용)과 `ix_chunks_embedding` 추가(`0002`) |
| v0.1.0 | 2026-12-03 | #5 | 첫 마이그레이션(`0001`) 추가. `chunks.embedding` 컬럼과 `ix_chunks_embedding` 인덱스를 WBS 3.2로 미룸 |
| v0.0.1 | 2026-12-03 | #3 | 최초 작성 |
