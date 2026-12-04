# PRISM 아키텍처

구성 요소와 데이터가 흐르는 순서를 정리한 문서다. 배경과 결정 이유는 [기획서](planning/PRISM_세부기획서_v0.3.md), 인터페이스는 [api-contract.md](api-contract.md), 테이블은 [db-schema.md](db-schema.md), 코드 구조는 [CONVENTIONS.md](CONVENTIONS.md) 9절에 있다.

![PRISM 아키텍처](assets/architecture.svg)

## 구성 요소

| 구성 요소 | 위치 | 역할 |
|---|---|---|
| 주제 팩 | `topic_packs/<이름>/` | Fact 스키마, 렌즈 정의, 원천 데이터, Mock fixture. 팩을 바꾸면 다른 업무에 적용된다 |
| 수집 | `application/ingest_records.py`, `extract_facts.py` | 원천 데이터를 chunk로 나누고, Fact를 추출하고, 공개 등급을 붙이고, 출처 충돌을 기록 |
| Fact Ledger | `facts`, `fact_sources` 테이블 | 확정된 사실의 저장소. 모든 렌즈가 여기서만 사실을 가져온다 |
| 렌즈 파이프라인 | `application/select_lens_facts.py`, `run_lenses.py`, `render_lens.py`, `supplement_evidence.py` | 렌즈별로 사실을 고르고 문장을 만들어 검사한 뒤 내보낸다. 렌즈끼리는 병렬 |
| LLM 게이트웨이 | `infrastructure/llm/` | LLM 호출이 지나는 유일한 경로 |
| API | `interfaces/http/`, `interfaces/sse/` | REST와 SSE |
| 화면 | `frontend/` (WBS 4.1에서 추가) | Multi-Lens View, Fact Trace, Lens Studio, Mock 재생 |

## 수집 순서

1. 원천 데이터를 chunk로 나누고 임베딩과 검색 토큰을 만들어 `chunks` 에 저장한다. 원문의 공개 등급은 `fact_schema.yaml` 의 `source_visibility` 표로 정한다.
2. LLM으로 목적과 무관한 Fact를 추출한다. 숫자, 시각, 식별자는 `statement` 가 아니라 `values` 에 넣는다.
3. `fact_schema.yaml` 의 표로 Fact와 값 각각에 공개 등급을 붙인다. LLM은 등급을 정하지 않는다.
4. 같은 값을 두고 출처가 다르게 말하면 `source_types` 순서가 앞선 출처의 값을 확정값으로 쓰고, 나머지를 `conflicts` 에 남긴다.

## Fact 추출 규칙

LLM은 "어느 원문이 어떤 값을 말했는지"만 뽑는다. 장애 하나의 chunk와 공통 문서를 한 번에 넘기고, 사실마다 유형, `statement`, 근거(원문 위치와 발췌), 값의 관측 목록을 받는다. 값은 원문마다 따로 받으며 원문끼리 달라도 LLM이 고르지 않는다. 나머지는 코드가 정한다.

- **공개 등급**: Fact와 값 모두 `fact_schema.yaml` 의 표를 그대로 쓴다. LLM의 응답에 등급이 있어도 읽지 않는다.
- **값의 형식**: 값 종류에 맞춰 저장 형식으로 바꾼다. 시각은 분 단위의 `Asia/Seoul` 시각으로 맞춘다. 초만 다른 두 시각은 같은 값이다.
- **근거 확인**: 발췌는 그 원문에 글자 그대로 있어야 한다. 값은 발췌에 적혀 있어야 한다. 시각(`14:04`)이나 버전(`v2.3.1`)의 일부인 숫자는 수로 보지 않는다. 시각은 발췌에 시:분으로 적혀 있어야 하고, 날짜는 그 원문을 기록한 날이나 그 전날이어야 한다. 발췌에 시각이 하나도 없을 때만 원문의 기록 시각(`occurred_at`)과 같은 값을 인정한다.
- **출처 충돌**: 같은 값 이름의 관측 중 `source_types` 순서가 가장 앞선 출처의 값을 확정한다. 순서가 같으면 먼저 온 관측을 쓴다. 값이 다른 관측은 `conflicts` 에 남기고 그 출처는 `sources` 에 넣지 않는다. LLM이 그 출처를 근거로 적었어도 뺀다. 확정값의 출처가 같은 값 이름으로 다른 값도 말했으면 그것도 `conflicts` 에 남긴다.
- **계산하는 값**: `fact_schema.yaml` 에서 `minutes_between: [a, b]` 를 단 값은 원문에서 뽑지 않고 확정된 두 시각의 차이로 계산한다. 장애 지속 시간이 여기에 해당한다. LLM이 이 값을 보내면 버린다.
- **버리는 것**: 모르는 유형, 숫자가 든 `statement`, 범위를 벗어난 `confidence`, 근거가 하나도 남지 않은 사실은 Fact를 통째로 버린다. 모르는 값 이름, 형식이 틀린 값, 근거 확인을 통과하지 못한 값은 그 값만 버린다. 버린 것은 사유와 함께 추출 결과에 남긴다.
- **Fact ID**: 남은 Fact에 순서대로 `F-<장애 ID에서 '-'를 뺀 것>-<두 자리 번호>` 를 붙인다.
- **다시 추출**: 장애 단위로 한다. 그 장애의 Fact를 모두 지우고 새로 넣으므로 Fact ID가 바뀔 수 있다. chunk를 다시 수집해 원문이 바뀌거나 지워졌으면 그 장애의 Fact를 다시 추출한다. 남은 Fact가 하나도 없으면 호출이 잘못된 것으로 보고 기존 Fact를 그대로 둔다.
- **LLM 호출**: 유스케이스는 `LanguageModel` 포트만 쓴다. 포트는 지시문, 입력, JSON 스키마를 받아 객체 하나를 돌려준다. 제공자별 구현은 `infrastructure/llm` 에 둔다.
- **LLM**: Claude를 쓴다. 모델은 `LLM_MODEL` 로 정하고 기본은 `claude-opus-5-5` 다. 응답은 구조화 출력(JSON 스키마)으로 받는다. 모델이 정책상 요청을 거절하면 API가 권장 모델로 같은 요청을 한 번 더 돌린다(서버 측 fallback). 그래도 거절되거나 응답이 출력 상한에서 잘리면 그 장애의 추출을 실패로 처리한다.
- **추출 명령**: `prism-extract <주제 팩> [장애 ID ...]`. 장애 하나가 트랜잭션 하나다. `LLM_API_KEY` 가 비어 있으면 아무것도 하지 않고 그 사실을 알린 뒤 종료 코드 1로 끝난다.

## 렌즈 실행 순서

렌즈 하나는 아래 단계를 거친다. 단계 이름은 SSE `stage` 이벤트의 값과 같다.

| 단계 | 하는 일 |
|---|---|
| retrieve | Ledger에서 이 장애의 Fact 중 `facts.include_types` 에 있고 `retrieval.hard_filters.max_visibility` 이하인 것을 모두 고른다. 등급이 맞지 않는 값은 Fact에서 떼어 낸다. 검색은 하지 않는다. 아래 "사실 선택"을 따른다 |
| render | 출력 스키마의 섹션 순서대로 문장을 만든다. `template` 섹션은 고정 문구를 그대로 쓴다. 문장마다 아래 "문장 처리"를 거친다 |
| verify | 검사에 실패한 문장을 모아 한 번 다시 요청한다. 다시 실패하면 버린다 |
| supplement | 필수 섹션이 비어 있을 때만 돈다. 아래 "근거 보충"을 따른다 |

마지막에 `verdict` 로 판정과 지표를 보낸다.

### 사실 선택

렌즈 하나의 렌더러 입력을 정하는 규칙이다. 장애의 Ledger를 한 번 읽어 렌즈마다 적용한다.

- **고르는 것**: 유형이 `facts.include_types` 에 있고 Fact의 등급이 `max_visibility` 이하인 Fact 전부. 순서는 Fact ID 순서다. 줄 세우거나 개수를 자르지 않는다.
- **떼어 내는 것**: 등급이 `max_visibility` 를 넘는 값, 그 값의 충돌 기록, 고르지 않은 Fact를 가리키는 `related_fact_ids`. Ledger의 Fact는 바뀌지 않는다.
- **근거 원문**: 원문의 등급(`source_visibility`)이 `max_visibility` 를 넘으면 `sources` 와 충돌 기록의 발췌를 비우고 원문 위치(`source_ref`)만 남긴다. 등급이 정해지지 않은 출처도 비운다. 내부 로그 한 줄에는 내부용 값이 함께 적혀 있기 때문이다. CS 렌즈는 고객 문의(`voc`)의 발췌만 받는다.
- **필수 섹션**: `required` 인 섹션의 `fact_types` 에 해당하는 Fact가 입력에 하나도 없으면 그 섹션과 유형을 함께 알린다. 근거 보충이 이 유형을 요청한다.
- **렌즈 정의의 검증**: Fact 스키마에 없는 유형, 렌즈의 등급으로는 받을 수 없는 유형, `include_types` 에 없는 유형을 쓰는 섹션, `fact_types` 가 없는 필수 섹션은 렌즈를 읽을 때 거부한다.
- **겹침률**: 두 렌즈가 함께 받은 Fact 수를 둘 중 하나라도 받은 Fact 수로 나눈 값이다. 값이 떼어졌는지는 보지 않고 Fact ID만 센다. 0.8 이상이면 기획서 D1을 다시 본다.
- **근거가 없는 Fact**: chunk가 지워져 근거가 하나도 남지 않았거나 확정값의 출처가 사라진 Fact가 있으면 그 장애의 선택을 멈추고 다시 추출하라고 알린다. 근거 일부만 지워지고 확정값의 출처가 남은 Fact는 그대로 쓴다.
- **확인 명령**: `prism-select <주제 팩> [장애 ID ...]`. 렌즈마다 고른 Fact, 채울 Fact가 없는 필수 섹션, 렌즈 쌍의 겹침률을 출력한다. LLM을 부르지 않는다. 어느 렌즈도 Fact를 받지 못한 장애가 있으면 종료 코드 1로 끝난다. 필수 섹션이 비거나 겹침률이 기준을 넘는 것은 출력으로만 알린다.

Mock fixture의 Fact 12개(`fixtures/facts_INC-0123.json`)로 잰 값은 다음과 같다. 실제 추출 결과로는 아직 재지 않았다.

| 렌즈 | 입력 Fact 수 | 채울 Fact가 없는 필수 섹션 |
|---|---|---|
| `dev_rca` | 7 | 없음 |
| `ops_action` | 7 | 없음 |
| `cs_customer_reply` | 4 | 없음 |
| `exec_brief` | 3 | `sla` (SLA Fact가 없어 근거 보충 대상) |

겹침률은 `dev_rca` 와 `ops_action` 이 56%로 가장 높고 나머지 쌍은 10~43%다. `exec_brief` 의 입력 3개는 모두 `ops_action` 의 입력에 들어 있다.

### 근거 보충

렌더러에는 Fact만 들어간다. 원문 chunk는 렌더러에 직접 들어가지 않고 문장이 인용할 수도 없다. 원문이 문장에 닿는 길은 Fact로 추출되는 것 하나다.

1. 비어 있는 필수 섹션의 `fact_types` 중 입력에 없던 유형을 모은다.
2. 원문 chunk를 가중 하이브리드 검색으로 찾는다. 범위는 이 장애의 chunk, 장애 시작 전 `time_window_hours` 안의 chunk, 장애에 속하지 않는 공통 문서(런북)다. 렌즈의 `max_visibility` 이하인 chunk만 쓰고, `source_weights` 와 `top_k` 를 적용한다.
3. 찾은 chunk에서 요청한 유형의 Fact만 추출한다. 수집 때와 같은 추출기와 같은 등급 표를 쓴다.
4. 새 Fact를 Ledger에 저장하고 `supplement` completed 이벤트로 알린다. 그 뒤로는 다른 렌즈와 GET /facts에서도 보인다.
5. 비어 있던 섹션만 한 번 다시 만든다. 새 Fact를 찾지 못했으면 다시 만들지 않고 `verdict` 가 `warn` 이 된다.

렌즈마다 한 번만 돈다.

### 문장 처리

모델은 문장을 `section`, 슬롯이 들어간 `text`, 인용한 `fact_ids` 로 내놓는다. 슬롯은 `{{F-INC0123-07.error_rate}}` 형식이다. 문장 하나는 아래 순서를 모두 통과해야 화면으로 나간다.

1. **슬롯 채움.** 슬롯을 Ledger의 값으로 바꾼다. 표기는 값의 `kind` 가 정한다. 슬롯이 가리키는 Fact는 모델이 `fact_ids` 에 적지 않았어도 인용에 넣는다.
2. **마스킹.** 렌즈의 `masking` 규칙에 걸리는 부분을 `[표시명]` 으로 바꾼다. 슬롯으로 채운 값도 대상이다. 표시명에는 숫자를 쓰지 않는다.
3. **검사.** 세 가지를 본다.
   - 인용이 하나 이상 있는가
   - 인용한 Fact와 슬롯의 값이 이 렌즈에 허용된 것인가
   - 슬롯으로 채운 부분 밖에 숫자가 없는가

화면에 한 번 나간 문장은 바뀌지 않는다. 재요청하거나 보충한 문장은 비어 있던 자리에 들어간다.

## 원천 데이터 형식

수집 명령(`prism-ingest`)은 주제 팩의 `data/` 폴더를 읽는다. 합성 데이터도 이 형식으로 만든다.

```
topic_packs/<이름>/data/
  <장애 ID>/incident.json    장애 한 건: incident_id, title, status, started_at, ended_at
  <장애 ID>/records.jsonl    그 장애의 원천 데이터. 한 줄이 한 건
  common/records.jsonl       런북처럼 여러 장애가 함께 쓰는 문서
```

`records.jsonl` 의 한 줄은 다음 필드를 가진다.

| 필드 | 설명 |
|---|---|
| `source_type` | 출처 종류. `fact_schema.yaml` 의 `source_types` 중 하나 |
| `source_ref` | 원문 위치. `<source_type>:<위치>` 형식이고 전체에서 겹치지 않는다. Fact의 근거가 이 값을 가리킨다 |
| `occurred_at` | 원문이 가리키는 시각. 시간대가 붙은 ISO 8601. 런북처럼 시각이 없으면 `null` |
| `content` | 원문. 로그 한 줄, 티켓 댓글 하나, 런북 한 항목처럼 근거로 가리킬 수 있는 단위로 쓴다 |

수집할 때 정해지는 것은 다음과 같다.

- **분할**: 원문이 `fact_schema.yaml` 의 `chunk_max_chars` 를 넘으면 줄 경계에서 나누고 `source_ref` 뒤에 `~1`, `~2` 를 붙인다.
- **검색 토큰**: 형태소 분석(Kiwi)으로 명사, 수사, 용언 어간, 어근, 영문·한자, 숫자, 일련번호만 남긴다. 분석기가 쪼개는 용어는 `fact_schema.yaml` 의 `search_terms` 에 넣는다. 검색할 때도 같은 토큰화를 쓴다.
- **임베딩**: Cohere `embed-v5.0-pro`, 1024차원. `EMBEDDING_API_KEY` 가 비어 있으면 임베딩만 건너뛰고 나머지는 저장한다.
- **재수집**: 같은 데이터를 다시 수집해도 행이 늘지 않는다. 수집한 범위(장애 하나 또는 공통 문서) 안에서 원천 데이터에 없는 chunk는 지운다. 폴더째 없앤 장애는 지우지 않는다. `source_ref` 가 다른 범위에 이미 있으면 그 범위의 수집을 멈춘다.
- **모델 변경**: `EMBEDDING_MODEL` 을 바꾸면 키를 넣은 채로 전체를 다시 수집한다. 행마다 모델 이름을 남기지 않으므로 일부만 다시 수집하면 서로 다른 모델의 임베딩이 섞인다.

## 원본의 위치

같은 정의를 두 곳에 두지 않는다. 다른 곳은 원본을 따라간다.

| 대상 | 원본 | 따라가는 것 |
|---|---|---|
| Fact 유형, 값 종류, 값별 공개 등급 | `topic_packs/<이름>/fact_schema.yaml` | 추출 프롬프트, 검사 규칙 |
| 렌즈 정의 | `topic_packs/<이름>/lenses/*.yaml` | `lenses` 테이블, GET /api/lenses |
| API 응답과 SSE 이벤트의 구조 | `domain` 과 `interfaces` 의 Pydantic 모델 | [api-contract.md](api-contract.md), Mock fixture |
| 테이블 | `infrastructure/db` 의 ORM 모델 | [db-schema.md](db-schema.md), Alembic 마이그레이션 |

문서와 코드가 같은지는 테스트가 확인한다. `backend/tests/contract` 는 응답과 계약 문서를, `backend/tests/integration` 은 DB의 테이블·컬럼 이름과 리비전을 DB 스펙과 대조한다. 타입과 제약은 테스트가 보지 않으므로 마이그레이션을 만들 때 직접 대조한다. 아직 코드가 없는 엔드포인트와 도메인 객체는 스펙 문서가 원본 역할을 하고, 구현할 때 문서에 맞춘다.

## 기획서와 다른 점

기획서 v0.3의 예시에서 아래를 바꿨다. 이유는 모두 구현 규칙과 맞추기 위한 것이다.

| 항목 | 기획서 | 확정 | 이유 |
|---|---|---|---|
| 시각 값의 `v` | `"14:02"` | ISO 8601 문자열 + 화면 표기 `display` | 시각은 시간대가 붙은 ISO 8601로 주고받는다(CONVENTIONS 7절) |
| Fact의 `sources` | 문자열 배열 | `source_ref`, `source_type`, `excerpt` 를 가진 객체 배열 | Fact Trace 카드에 원문을 보여 주기 위해 |
| 렌즈의 공개 등급 필터 | `visibility: [public, cs]` | `max_visibility: cs` | 등급에 순서가 있어 상한 하나로 충분하고, `[public, internal]` 같은 잘못된 조합을 막는다 |
| 렌즈의 `exclude_types` | 있음 | 없음 | `include_types` 와 공개 등급으로 같은 결과가 나온다 |
| 인사말, 사과 문장 | 언급 없음 | 출력 스키마의 `template` 섹션 | 인용할 사실이 없는 문장을 모델이 쓰면 인용 검사에 걸린다 |
| `5xx` 같은 표기 | `statement` 에 포함 | `values` 의 `id` 값 | 슬롯 밖 숫자 검사와 충돌한다 |
| 원문 chunk의 쓰임 (D2) | 렌즈가 Fact와 원문 chunk를 둘 다 검색하는 이중 경로 | 렌더러에는 Fact만 들어가고, chunk는 근거 보충에서 Fact로 추출될 때만 쓰인다 | 문장은 Fact만 인용할 수 있어 chunk에서 온 내용은 인용 검사를 통과하지 못한다 |
| Fact 유형 필터 (D1) | 차단은 공개 등급만, 나머지는 가중치 | `include_types` 에 없는 유형은 들어가지 않는다 | 장애 1건의 Fact는 전부 들어갈 수 있는 양이라 가중치로 줄 세울 필요가 없다. 검색 가중치는 근거 보충에서만 쓴다 |
| 단계 | `retrieve → render → mask → verify` | `retrieve → render → verify → supplement`. 마스킹과 검사는 `render` 안에서 문장마다 하고, `verify` 는 실패한 문장의 재요청이다 | 문장 단위로 내보내려면 마스킹과 검사가 문장마다 끝나야 한다 |
| 출처 종류 | `voc`, `faq`, `incident_report`, `runbook`, `log`, `commit` | `log`, `alert`, `deploy`, `commit`, `ticket`, `runbook`, `voc` | 8.2의 원천 데이터 구성에 맞췄다 |
| 출처 우선순위 | 로그·알람 > 티켓 > VOC | `source_types` 의 순서. 로그와 알람 사이에도 순서가 있고 배포·커밋·런북이 추가됐다 | 같은 순위가 있으면 확정값을 정할 수 없다 |
| CS 렌즈의 섹션 | 인사, 증상, 해결 방법, ETA, 사과와 후속 안내 | 인사, 상황 안내(ETA 포함), 해결 방법, 사과 | ETA Fact가 없는 장애에서 필수 섹션이 비지 않게 하기 위해 |
| 근거율 (9장) | 인용한 문장 수 / 전체 문장 수 | 나간 문장 수 / (나간 문장 수 + 버린 문장 수) | 인용이 없는 문장은 화면에 나가지 않아 원래 정의로는 항상 1이다 |
| 첫 문장 시간 (9장) | 첫 문장 | 첫 `generated` 문장 | 고정 문구는 생성 지연을 보여 주지 않는다 |

## 정해지지 않은 것

| 항목 | 정하는 시점 |
|---|---|
| 검색 결과를 다시 정렬하는 리랭크(Cohere Rerank)를 쓸지 | WBS 3.9. 근거 보충 검색의 품질을 보고 정한다 |
| 질의 임베딩에 쓸 모델. `embed-v5.0-fast` 는 `pro` 와 임베딩 공간이 같아 섞어 쓸 수 있다 | WBS 3.9 |
| 공통 문서만 다시 수집했을 때 어느 장애의 Fact를 다시 추출할지. 지금은 장애마다 직접 다시 추출한다 | WBS 3.9 |
| Fact ID의 번호 자리수. 지금은 두 자리라 한 장애의 Fact가 99개를 넘으면 ID 순서가 어긋난다 | WBS 2.1 (데이터 규모가 정해질 때) |
| 정답 Fact 대비 재현율을 재는 방법과 정답 목록의 형식 | WBS 2.1, 3.3 |
| 주제 팩의 렌즈 정의를 `lenses` 테이블에 넣는 시점과 방법. 지금은 사실 선택이 YAML을 직접 읽는다 | WBS 3.8 (렌즈 조회 API를 넣을 때) |
| Fact Trace 카드(GET /facts)의 근거 발췌에도 등급을 적용할지. 렌즈 입력에서는 등급이 넘는 발췌를 비운다 | WBS 3.8 |
| 마스킹 규칙의 정의(이름별 패턴, 사전, 표시명)와 파일 위치. fixture의 표시명은 임시 값이다 | WBS 2.1, 3.7 |
| 마스킹을 시연할 렌즈와 데이터. CS 렌즈는 내부 값이 입력에 없어 가릴 것이 거의 없다 | WBS 2.1 |
| 진행 중인 장애(`ended_at` 없음, `eta` Fact)의 데이터와 fixture | WBS 2.1 |
| Lens Studio 화면이 4축 선택으로 렌즈 설정을 만드는 방법. 서버는 검증만 한다 | WBS 4.4 |
| 5번째 렌즈(`client_postmortem`)의 정의와 재생용 fixture | WBS 4.4 |
| 실제 응답을 fixture 형식으로 저장하는 수단 | WBS 5.1 |
| 효율 지표의 수작업 기준 시간을 전달하는 방법 | WBS 2.2, 4.5 |
