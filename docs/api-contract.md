# PRISM API 스펙

| 항목 | 값 |
|---|---|
| 버전 | v0.0.1 |
| 최종 수정일 | 2026-12-03 |
| 코드 기준 | FastAPI `version` = 0.0.1 (백엔드 코드는 WBS 3.1에서 추가하며, 그때 이 값에 맞춘다) |

프론트엔드와 백엔드가 주고받는 REST 응답과 SSE 이벤트의 정의다. 모든 인터페이스가 따르는 공통 규칙은 [CONVENTIONS.md](CONVENTIONS.md) 7절, 이 문서의 양식과 버전 규칙은 8절에 있다.

## 공통

- 경로는 `/api` 로 시작한다. 요청과 응답은 JSON이고 필드는 snake_case다.
- 시각은 시간대가 붙은 ISO 8601 문자열이다(`2026-12-01T14:02:00+09:00`).
- 값이 없는 필드는 `null`, 빈 목록은 `[]` 로 보낸다. 목록 응답은 `{"items": [...]}` 형식이다.
- 오류 응답은 `{"error": {"code", "message", "detail"}}` 형식 하나다. 코드 목록은 [오류 코드](#오류-코드).
- 타입 열의 `string \| null` 은 `null` 이 올 수 있다는 뜻이다. 필수 열이 Y이면 키가 항상 있다.

## 공용 객체

여러 엔드포인트와 이벤트에 같은 구조로 나오는 객체다.

### Fact

Fact Ledger의 사실 하나. Fact 유형과 값 이름은 주제 팩의 `fact_schema.yaml` 이 정한다.

#### 필드

| depth | 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|---|
| 1 | fact_id | string | Y | Fact ID. 예: `F-INC0123-07` |
| 1 | incident_id | string | Y | 이 Fact가 속한 장애의 ID |
| 1 | type | string | Y | Fact 유형. `fact_schema.yaml` 의 `fact_types` 키 중 하나 |
| 1 | statement | string | Y | 사실을 설명하는 문장. 숫자, 시각, 식별자를 쓰지 않는다 |
| 1 | visibility | string | Y | Fact의 공개 등급. `public`, `cs`, `internal` 중 하나 |
| 1 | values | object | Y | 값 이름을 키로 하는 객체. 값이 없으면 `{}` |
| 2 | values.{key}.v | string \| number | Y | 확정값. 표현 방식은 `kind` 에 따른다 |
| 2 | values.{key}.kind | string | Y | 값 종류. `time`, `duration`, `percent`, `count`, `id` 중 하나 |
| 2 | values.{key}.unit | string \| null | Y | `count` 의 단위(`건` 등). 다른 종류는 `null` |
| 2 | values.{key}.visibility | string | Y | 값의 공개 등급. Fact의 등급보다 낮을 수 없다 |
| 2 | values.{key}.display | string | Y | 화면에 쓰는 표기. 슬롯에 채워지는 문자열과 같다 |
| 1 | sources | array | Y | 근거가 된 원문 목록. 하나 이상 |
| 2 | sources[].source_ref | string | Y | 원문 위치. `<source_type>:<위치>` 형식. 예: `ticket:OPS-4411#c3` |
| 2 | sources[].source_type | string | Y | 출처 종류. `log`, `alert`, `deploy`, `commit`, `ticket`, `runbook`, `voc` 중 하나 |
| 2 | sources[].excerpt | string | Y | 원문에서 근거가 되는 부분 |
| 1 | conflicts | array | Y | 출처끼리 값이 달랐던 기록. 없으면 `[]` |
| 2 | conflicts[].key | string | Y | 값 이름 |
| 2 | conflicts[].v | string \| number | Y | 채택되지 않은 값 |
| 2 | conflicts[].display | string | Y | 채택되지 않은 값의 화면 표기 |
| 2 | conflicts[].source_ref | string | Y | 채택되지 않은 값의 출처 |
| 2 | conflicts[].source_type | string | Y | 채택되지 않은 값의 출처 종류 |
| 2 | conflicts[].excerpt | string | Y | 채택되지 않은 값이 적힌 원문 |
| 2 | conflicts[].adopted_source_ref | string | Y | 확정값의 출처. 이 Fact의 `sources` 중 하나 |
| 2 | conflicts[].resolved_by | string | Y | 확정 방법. 현재는 `source_priority` 하나 |
| 1 | confidence | number | Y | 추출 신뢰도. 0과 1 사이 |
| 1 | related_fact_ids | array of string | Y | 관련 Fact의 ID 목록. 없으면 `[]` |

값 종류별 표현은 다음과 같다.

| kind | `v` | `display` 예 |
|---|---|---|
| time | ISO 8601 문자열 | `14:02` |
| duration | 분 단위 정수 | `39분` |
| percent | 0과 1 사이의 소수 | `18%` |
| count | 정수 | `1,240건` |
| id | 문자열 | `v2.3.1` |

이 API는 운영자 화면용이라 Fact를 등급으로 걸러 내지 않고 모두 반환한다. 등급 필터는 렌즈가 문장을 만들 때 적용한다.

#### 예시

```json
{
  "fact_id": "F-INC0123-07",
  "incident_id": "INC-0123",
  "type": "impact_scope",
  "statement": "로그인 API 요청 일부가 서버 오류로 실패함",
  "visibility": "public",
  "values": {
    "start": { "v": "2026-12-01T14:02:00+09:00", "kind": "time", "unit": null, "visibility": "public", "display": "14:02" },
    "error_rate": { "v": 0.18, "kind": "percent", "unit": null, "visibility": "internal", "display": "18%" }
  },
  "sources": [
    { "source_ref": "log:api-gw/2026-12-01T14:02", "source_type": "log", "excerpt": "..." }
  ],
  "conflicts": [
    { "key": "start", "v": "2026-12-01T14:05:00+09:00", "display": "14:05", "source_ref": "ticket:OPS-4411#c1", "source_type": "ticket", "excerpt": "...", "adopted_source_ref": "log:api-gw/2026-12-01T14:02", "resolved_by": "source_priority" }
  ],
  "confidence": 0.91,
  "related_fact_ids": ["F-INC0123-03", "F-INC0123-09"]
}
```

### Lens

렌즈 정의 하나. 주제 팩의 `lenses/*.yaml` 과 같은 구조다. YAML에서 생략한 필드는 응답에서 `null`, `[]`, `false` 로 채워진다.

#### 필드

| depth | 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|---|
| 1 | lens_id | string | Y | 렌즈 ID. 소문자, 숫자, 밑줄만 쓴다 |
| 1 | name | string | Y | 패널 제목으로 쓰는 이름 |
| 1 | topic_pack | string | Y | 이 렌즈가 속한 주제 팩 이름. YAML에는 없고 파일이 놓인 폴더로 정해진다 |
| 1 | is_default | boolean | Y | 장애를 열면 자동으로 실행되는 기본 세트인지 |
| 1 | sort_order | integer | Y | 목록과 패널의 순서. 작은 값이 먼저 |
| 1 | origin | string | Y | `pack`(주제 팩 파일) 또는 `studio`(Lens Studio로 추가) |
| 1 | axes | object | Y | 4축 정의 |
| 2 | axes.who | string | Y | 읽는 사람 |
| 2 | axes.why | string | Y | 내려야 하는 결정 |
| 2 | axes.when | string | Y | 시점 |
| 2 | axes.how | object | Y | 형식과 채널 |
| 3 | axes.how.channel | string | Y | 나가는 채널 |
| 3 | axes.how.format | string | Y | 문서 형식 |
| 3 | axes.how.max_chars | integer | Y | 전체 분량 상한 |
| 3 | axes.how.tone | string | Y | 문체 지시 |
| 1 | retrieval | object | Y | 공개 등급 필터와 근거 보충 때의 원문 검색 정책 |
| 2 | retrieval.source_weights | object | Y | 근거 보충에서 원문을 검색할 때 쓰는 가중치(number). 키는 출처 종류이고, 없는 종류는 1.0으로 본다 |
| 2 | retrieval.hard_filters | object | Y | 보안 목적의 차단 조건 |
| 3 | retrieval.hard_filters.max_visibility | string | Y | 이 렌즈가 받을 수 있는 가장 높은 공개 등급 |
| 2 | retrieval.time_window_hours | integer | Y | 근거 보충에서 장애 시작 시각보다 얼마나 앞선 원문까지 찾을지(시간) |
| 2 | retrieval.top_k | integer | Y | 근거 보충에서 가져오는 원문 개수 |
| 1 | facts | object | Y | Fact 유형 필터 |
| 2 | facts.include_types | array of string | Y | 이 렌즈가 받는 Fact 유형. 여기에 없는 유형은 렌더러에 들어가지 않는다 |
| 1 | masking | array of string | Y | 적용할 마스킹 규칙 이름. 없으면 `[]` |
| 1 | output_schema | array | Y | 섹션 목록. 배열 순서가 화면 순서다 |
| 2 | output_schema[].section | string | Y | 섹션 ID. 렌즈 안에서 유일 |
| 2 | output_schema[].title | string | Y | 섹션 제목 |
| 2 | output_schema[].kind | string | Y | `generated`(모델이 문장 생성) 또는 `template`(고정 문구) |
| 2 | output_schema[].text | string \| null | Y | `template` 의 고정 문구. `generated` 는 `null` |
| 2 | output_schema[].format | string \| null | Y | `paragraph`, `bullets`, `checklist` 중 하나. `template` 은 `null` |
| 2 | output_schema[].required | boolean | Y | 문장이 하나도 없으면 경고로 처리하는 섹션인지. `template` 은 `false` |
| 2 | output_schema[].fact_types | array of string | Y | 이 섹션을 채우는 Fact 유형. 근거 보충 때 요청하는 유형이 된다. `template` 은 `[]` |
| 2 | output_schema[].max_sentences | integer \| null | Y | 섹션의 문장 수 상한. `template` 은 `null` |

`checklist` 와 `bullets` 의 번호와 기호는 화면이 만든다. 문장의 `text` 에는 들어 있지 않다. 번호는 그 섹션에서 화면에 나와 있는 문장을 `order` 순으로 세어 매긴다. 늦게 도착한 문장이 중간에 들어오면 뒤 항목의 번호가 밀린다.

### Sentence

화면에 나가는 문장 하나. 슬롯 채움, 마스킹, 검사를 모두 통과한 것만 전달된다.

#### 필드

| depth | 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|---|
| 1 | sentence_id | string | Y | 문장 ID. 한 스트림 안에서 유일 |
| 1 | section | string | Y | 이 문장이 속한 섹션 ID(`output_schema[].section`) |
| 1 | order | integer | Y | 섹션 안에서의 위치. 0부터 시작한다 |
| 1 | kind | string | Y | `generated` 또는 `template` |
| 1 | origin | string | Y | `initial`(첫 생성), `retry`(검사 실패 후 재요청), `supplement`(근거 보충 후 생성) |
| 1 | text | string | Y | 화면에 그대로 쓰는 문장. 마스킹된 부분은 `[표시명]` 으로 바뀌어 있다 |
| 1 | citations | array | Y | 인용 목록. `generated` 는 하나 이상, `template` 은 `[]` |
| 2 | citations[].fact_id | string | Y | 인용한 Fact의 ID |
| 2 | citations[].value_keys | array of string | Y | 문장에 슬롯으로 들어간 값 이름. 없으면 `[]`. 채운 뒤 마스킹된 값도 포함한다 |
| 1 | masked_count | integer | Y | 이 문장에서 마스킹 규칙이 가린 항목 수 |

- `citations` 는 모델이 인용한 Fact와 슬롯이 가리키는 Fact를 합친 것이다. 인용 대상은 Fact뿐이고 원문 chunk는 인용하지 않는다.
- 마스킹 표시는 대괄호 안에 규칙의 표시명을 쓴 형태다(`[담당자]`, `[내부 서버]`). 표시명에는 숫자를 쓰지 않는다. 표시명은 주제 팩의 마스킹 규칙이 정한다.
- `order` 는 문장을 처음 만들 때 정해지고 재요청해도 바뀌지 않는다. 재요청 후에도 실패한 문장의 `order` 는 비어 있는 채로 남는다.
- 문장은 `order` 순서대로 도착하지 않을 수 있다. 재요청하거나 근거를 보충한 문장은 뒤에 도착해 빈자리를 채운다. 화면은 `(section, order)` 로 위치를 정한다.
- 이미 전달된 `(section, order)` 의 문장은 다시 오지 않는다.

## 상태

### GET /api/health

서버 상태와 계약 버전을 확인한다.

#### 응답 200

| depth | 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|---|
| 1 | status | string | Y | 항상 `ok` |
| 1 | contract_version | string | Y | 이 문서의 버전. 예: `0.0.1` |

## 주제 팩

### GET /api/topic-packs/{topic_pack}

주제 팩의 Fact 스키마 요약을 반환한다. Lens Studio의 선택 목록에 쓴다.

#### 응답 200

| depth | 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|---|
| 1 | topic_pack | string | Y | 주제 팩 이름 |
| 1 | visibility_levels | array of string | Y | 공개 등급. 낮은 등급부터 |
| 1 | source_types | array of string | Y | 출처 종류. 우선순위가 높은 것부터 |
| 1 | fact_types | array | Y | Fact 유형 목록 |
| 2 | fact_types[].type | string | Y | 유형 이름 |
| 2 | fact_types[].description | string | Y | 유형 설명 |
| 2 | fact_types[].visibility | string | Y | 유형의 공개 등급 기본값 |
| 1 | masking_rules | array | Y | 마스킹 규칙 목록 |
| 2 | masking_rules[].rule | string | Y | 규칙 이름. 렌즈의 `masking` 에 쓰는 값 |
| 2 | masking_rules[].label | string | Y | 문장에 들어가는 표시명. 예: `담당자` |

#### 오류

| 상태 | code | 상황 |
|---|---|---|
| 404 | TOPIC_PACK_NOT_FOUND | 해당 주제 팩이 없음 |

## 장애

### GET /api/incidents

장애 목록을 최근 시작 순으로 반환한다.

#### 응답 200

| depth | 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|---|
| 1 | items | array | Y | 장애 목록 |
| 2 | items[].incident_id | string | Y | 장애 ID. 예: `INC-0123` |
| 2 | items[].title | string | Y | 장애 제목 |
| 2 | items[].status | string | Y | `ongoing` 또는 `resolved` |
| 2 | items[].started_at | string | Y | 시작 시각 |
| 2 | items[].ended_at | string \| null | Y | 종료 시각. 진행 중이면 `null` |
| 2 | items[].fact_count | integer | Y | Fact 수 |

### GET /api/incidents/{incident_id}

장애 하나의 요약과 타임라인을 반환한다.

#### 응답 200

| depth | 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|---|
| 1 | incident_id | string | Y | 장애 ID |
| 1 | title | string | Y | 장애 제목 |
| 1 | status | string | Y | `ongoing` 또는 `resolved` |
| 1 | started_at | string | Y | 시작 시각. `impact_scope` Fact의 `start` 와 같은 값 |
| 1 | ended_at | string \| null | Y | 종료 시각. `impact_scope` Fact의 `end` 와 같은 값. 진행 중이면 `null` |
| 1 | topic_pack | string | Y | 이 장애가 속한 주제 팩 이름 |
| 1 | fact_count | integer | Y | Fact 수 |
| 1 | conflict_count | integer | Y | 출처 충돌이 기록된 Fact 수 |
| 1 | timeline | array | Y | 시각 순으로 정렬된 타임라인 |
| 2 | timeline[].at | string | Y | 시각 |
| 2 | timeline[].label | string | Y | 표시할 문구. 해당 Fact의 `statement` 와 같다 |
| 2 | timeline[].fact_id | string | Y | 이 항목의 근거 Fact |

타임라인은 `fact_schema.yaml` 에서 `timeline_value` 를 지정한 유형의 Fact로 만든다.

#### 오류

| 상태 | code | 상황 |
|---|---|---|
| 404 | INCIDENT_NOT_FOUND | `incident_id` 에 해당하는 장애가 없음 |

### GET /api/incidents/{incident_id}/facts

장애의 Fact 전체를 `fact_id` 순으로 반환한다. 근거 보충으로 새로 추출된 Fact도 Ledger에 저장되므로 그 뒤의 호출에는 포함된다.

#### 응답 200

| depth | 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|---|
| 1 | items | array of [Fact](#fact) | Y | Fact 목록 |

#### 오류

| 상태 | code | 상황 |
|---|---|---|
| 404 | INCIDENT_NOT_FOUND | `incident_id` 에 해당하는 장애가 없음 |

## 렌즈

### GET /api/lenses

등록된 렌즈를 `sort_order` 순으로 반환한다.

#### 요청

| 위치 | 이름 | 타입 | 필수 | 설명 |
|---|---|---|---|---|
| query | topic_pack | string | N | 이 주제 팩의 렌즈만 반환한다. 생략하면 전체 |

#### 응답 200

| depth | 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|---|
| 1 | items | array of [Lens](#lens) | Y | 렌즈 목록 |

### POST /api/lenses

렌즈를 추가한다. Lens Studio와 YAML 업로드가 이 엔드포인트를 쓴다.

#### 요청

본문은 JSON이고 [Lens](#lens)에서 `is_default`, `origin`, `sort_order` 를 뺀 구조다. 서버가 `is_default` 는 `false`, `origin` 은 `studio`, `sort_order` 는 그 주제 팩의 마지막 순서 다음 값으로 정한다.

- `output_schema` 의 항목은 YAML과 같은 생략을 허용한다. `template` 섹션은 `section`, `title`, `kind`, `text` 만, `generated` 섹션은 `text` 를 빼고 보내도 된다. 생략한 필드는 서버가 Lens 표의 기본값으로 채운다.
- 렌즈 설정(`retrieval`, `facts`, `output_schema`)은 요청하는 쪽이 만든다. 서버는 4축 값으로 설정을 만들어 주지 않고 검증만 한다.
- YAML 파일을 올릴 때는 화면이 JSON으로 바꾸고 `topic_pack` 을 넣어 보낸다.

#### 응답 201

추가된 [Lens](#lens) 하나.

#### 오류

| 상태 | code | 상황 |
|---|---|---|
| 409 | LENS_ALREADY_EXISTS | 같은 `lens_id` 가 이미 있음 |
| 404 | TOPIC_PACK_NOT_FOUND | `topic_pack` 에 해당하는 주제 팩이 없음 |
| 422 | VALIDATION_FAILED | 필드 누락, 형식 오류, `fact_schema.yaml` 에 없는 Fact 유형·출처 종류·공개 등급, 정의되지 않은 마스킹 규칙 |

## 스트림

### GET /api/incidents/{incident_id}/stream

장애 하나에 대해 렌즈 여러 개를 동시에 실행하고 결과를 SSE로 보낸다. 응답의 `Content-Type` 은 `text/event-stream` 이다.

#### 요청

| 위치 | 이름 | 타입 | 필수 | 설명 |
|---|---|---|---|---|
| path | incident_id | string | Y | 장애 ID |
| query | lens_ids | string | N | 쉼표로 구분한 렌즈 ID. 생략하면 기본 세트(장애의 주제 팩에 속하고 `is_default` 가 `true` 인 렌즈) 전체 |

#### 오류

스트림을 시작하기 전의 오류는 일반 HTTP 오류로 응답한다. 시작한 뒤의 오류는 [event: error](#event-error)로 보낸다.

| 상태 | code | 상황 |
|---|---|---|
| 404 | INCIDENT_NOT_FOUND | `incident_id` 에 해당하는 장애가 없음 |
| 404 | LENS_NOT_FOUND | `lens_ids` 에 등록되지 않은 렌즈가 있음 |

#### 이벤트 순서

모든 이벤트의 `data` 는 JSON 객체 하나이고 `lens_id` 와 `seq` 를 가진다. `seq` 는 렌즈마다 1부터 시작해 1씩 늘어난다. 렌즈 여러 개의 이벤트는 섞여서 도착한다.

렌즈 하나의 이벤트는 아래 순서로 온다.

1. `stage` retrieve started → `stage` retrieve completed
2. `stage` render started → `sentence` 0개 이상(`origin` 이 `initial`) → `stage` render completed
3. `stage` verify started → `sentence` 0개 이상(`origin` 이 `retry`) → `stage` verify completed
4. 필수 섹션이 비어 있을 때만: `stage` supplement started → `stage` supplement completed. 새 Fact를 찾았으면 이어서 `stage` render started → `sentence` 0개 이상(`origin` 이 `supplement`) → `stage` render completed
5. `verdict`

4번은 렌즈마다 최대 한 번이다. 보충 후에 만든 문장은 검사에 실패해도 다시 요청하지 않고 버린다.

렌즈가 도중에 실패하면 `error` 를 보내고 그 렌즈의 이벤트는 거기서 끝난다. 모든 렌즈가 `verdict` 또는 `error` 로 끝나면 `done` 을 보내고 연결을 닫는다. `done` 없이 연결이 끊기면 비정상 종료다.

#### 연결

- 서버는 `id:` 줄을 보내지 않는다. 끊긴 지점부터 이어 받는 기능은 없다.
- 클라이언트는 `done` 을 받거나 연결 오류가 나면 바로 연결을 닫는다. 자동으로 다시 연결하지 않는다. 브라우저의 `EventSource` 는 서버가 연결을 닫으면 스스로 다시 연결하므로 `done` 처리에서 반드시 `close()` 를 부른다.
- 같은 요청을 다시 보내면 렌즈가 처음부터 다시 실행된다. 결과 문장은 이전과 다를 수 있다.

### event: stage

렌즈의 단계가 시작되거나 끝났음을 알린다.

#### 필드

| depth | 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|---|
| 1 | lens_id | string | Y | 렌즈 ID |
| 1 | seq | integer | Y | 렌즈별 순번 |
| 1 | stage | string | Y | `retrieve`(Ledger에서 사실 선택), `render`(문장 생성과 문장별 슬롯 채움·마스킹·검사), `verify`(검사에 실패한 문장 재요청), `supplement`(원문을 다시 찾아 Fact 추출) 중 하나 |
| 1 | status | string | Y | `started` 또는 `completed` |
| 1 | fact_ids | array of string | Y | `retrieve` completed: 렌더러에 들어가는 Fact. `supplement` completed: 보충으로 새로 추출된 Fact(못 찾았으면 `[]`). 그 외에는 `[]` |
| 1 | new_facts | array of [Fact](#fact) | Y | `supplement` completed: `fact_ids` 에 해당하는 Fact 객체. 그 외에는 `[]`. 화면은 이것을 가지고 있는 Fact 목록에 더한다 |
| 1 | target_sections | array of string | Y | `supplement` started: 채우려는 섹션 ID. 그 외에는 `[]` |
| 1 | requested_fact_types | array of string | Y | `supplement` started: 부족해서 요청한 Fact 유형. 그 외에는 `[]` |
| 1 | retried_count | integer \| null | Y | `verify` completed: 재요청한 문장 수. 그 외에는 `null` |

#### 예시

```
event: stage
data: {"lens_id":"dev_rca","seq":2,"stage":"retrieve","status":"completed","fact_ids":["F-INC0123-03","F-INC0123-07"],"new_facts":[],"target_sections":[],"requested_fact_types":[],"retried_count":null}
```

### event: sentence

검사를 통과한 문장 하나를 전달한다.

#### 필드

| depth | 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|---|
| 1 | lens_id | string | Y | 렌즈 ID |
| 1 | seq | integer | Y | 렌즈별 순번 |
| 1 | sentence | [Sentence](#sentence) | Y | 문장 하나 |

#### 예시

```
event: sentence
data: {"lens_id":"exec_brief","seq":4,"sentence":{"sentence_id":"exec_brief:impact:0","section":"impact","order":0,"kind":"generated","origin":"initial","text":"로그인 장애 39분, 영향 18%.","citations":[{"fact_id":"F-INC0123-07","value_keys":["duration","error_rate"]}],"masked_count":0}}
```

### event: verdict

렌즈 하나의 생성이 끝났음을 알리고 판정과 지표를 전달한다.

#### 필드

| depth | 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|---|
| 1 | lens_id | string | Y | 렌즈 ID |
| 1 | seq | integer | Y | 렌즈별 순번 |
| 1 | status | string | Y | `pass` 또는 `warn`. `dropped_count` 가 1 이상이거나 `unfilled_sections` 가 비어 있지 않으면 `warn` |
| 1 | unfilled_sections | array of string | Y | 문장이 하나도 없는 필수 섹션의 ID. 없으면 `[]` |
| 1 | metrics | object | Y | 렌즈별 지표 |
| 2 | metrics.sentence_count | integer | Y | 화면에 나간 `generated` 문장 수 |
| 2 | metrics.template_count | integer | Y | 화면에 나간 `template` 문장 수 |
| 2 | metrics.blocked_count | integer | Y | 첫 검사에서 실패한 문장 수 |
| 2 | metrics.dropped_count | integer | Y | 재요청 후에도 실패해 화면에 나가지 않은 문장 수 |
| 2 | metrics.masked_count | integer | Y | 마스킹 규칙이 가린 항목 수의 합 |
| 2 | metrics.grounded_rate | number | Y | 근거율. `sentence_count / (sentence_count + dropped_count)`. 분모가 0이면 0 |
| 2 | metrics.input_fact_count | integer | Y | 렌더러에 들어간 Fact 수. 보충으로 추출된 Fact를 포함한다 |
| 2 | metrics.first_sentence_ms | integer \| null | Y | 스트림 시작부터 첫 `generated` 문장까지 걸린 시간. `template` 문장은 세지 않는다. 없으면 `null` |
| 2 | metrics.elapsed_ms | integer | Y | 스트림 시작부터 이 이벤트까지 걸린 시간 |

#### 예시

```
event: verdict
data: {"lens_id":"dev_rca","seq":13,"status":"pass","unfilled_sections":[],"metrics":{"sentence_count":6,"template_count":0,"blocked_count":0,"dropped_count":0,"masked_count":0,"grounded_rate":1.0,"input_fact_count":7,"first_sentence_ms":1600,"elapsed_ms":6700}}
```

### event: error

스트림 도중의 오류를 알린다.

#### 필드

| depth | 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|---|
| 1 | lens_id | string \| null | Y | 실패한 렌즈의 ID. 스트림 전체의 오류면 `null` |
| 1 | seq | integer \| null | Y | 렌즈별 순번. `lens_id` 가 `null` 이면 `null` |
| 1 | code | string | Y | 오류 코드 |
| 1 | message | string | Y | 사람이 읽는 설명 |

`lens_id` 가 있는 오류는 그 렌즈만 끝내고 다른 렌즈는 계속된다. `lens_id` 가 `null` 인 오류 뒤에는 바로 `done` 이 온다.

### event: done

스트림의 끝을 알린다. 이 이벤트 뒤에 서버가 연결을 닫는다.

#### 필드

| depth | 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|---|
| 1 | lens_id | null | Y | 항상 `null` |
| 1 | seq | null | Y | 항상 `null` |
| 1 | incident_id | string | Y | 장애 ID |
| 1 | elapsed_ms | integer | Y | 스트림 전체에 걸린 시간 |

## 오류 코드

| code | HTTP 상태 | SSE | 설명 |
|---|---|---|---|
| INCIDENT_NOT_FOUND | 404 | | 장애가 없음 |
| LENS_NOT_FOUND | 404 | | 렌즈가 없음 |
| TOPIC_PACK_NOT_FOUND | 404 | | 주제 팩이 없음 |
| LENS_ALREADY_EXISTS | 409 | | 같은 ID의 렌즈가 이미 있음 |
| VALIDATION_FAILED | 422 | | 요청 본문 검증 실패. `detail` 에 필드별 사유 |
| LLM_UNAVAILABLE | | Y | LLM 호출 실패 |
| LLM_TIMEOUT | | Y | LLM 응답 시간 초과 |
| INTERNAL_ERROR | 500 | Y | 그 밖의 서버 오류 |

## Mock fixture

프론트엔드가 백엔드 없이 개발하고, 데모에서 캐시 폴백으로 쓰는 파일이다. 주제 팩의 `fixtures/` 에 둔다.

| 파일 | 대응하는 엔드포인트 | 내용 |
|---|---|---|
| `topic_packs/incident/fixtures/topic_pack.json` | GET /api/topic-packs/incident | 응답 본문 그대로 |
| `topic_packs/incident/fixtures/incidents.json` | GET /api/incidents | 응답 본문 그대로 |
| `topic_packs/incident/fixtures/incident_INC-0123.json` | GET /api/incidents/INC-0123 | 응답 본문 그대로 |
| `topic_packs/incident/fixtures/facts_INC-0123.json` | GET /api/incidents/INC-0123/facts | 스트림을 시작하기 전의 응답 본문. 근거 보충으로 생기는 Fact는 들어 있지 않고 스트림의 `new_facts` 로 온다 |
| `topic_packs/incident/fixtures/lenses.json` | GET /api/lenses | 응답 본문 그대로 |
| `topic_packs/incident/fixtures/stream_INC-0123.json` | GET /api/incidents/INC-0123/stream | 아래 형식. 정상 경로: 렌즈 4개 모두 `pass`, 재요청 1건, 근거 보충 1건, 마스킹 1건 |
| `topic_packs/incident/fixtures/stream_INC-0123_edge.json` | 같음 | 아래 형식. 예외 경로: 버려진 문장과 채우지 못한 섹션으로 인한 `warn`, 렌즈 하나의 `error` |

스트림 fixture는 이벤트를 시간 순으로 담은 JSON 파일이다.

| depth | 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|---|
| 1 | contract_version | string | Y | 이 문서의 버전. 예: `0.0.1` |
| 1 | incident_id | string | Y | 장애 ID |
| 1 | lens_ids | array of string | Y | 이 스트림에 들어 있는 렌즈 |
| 1 | events | array | Y | 이벤트 목록. `at_ms` 오름차순 |
| 2 | events[].at_ms | integer | Y | 스트림 시작부터 이 이벤트를 내보낼 때까지의 시간 |
| 2 | events[].event | string | Y | 이벤트 이름 |
| 2 | events[].data | object | Y | 이벤트의 `data`. 위 이벤트 정의와 같은 구조 |

현재 fixture는 손으로 쓴 S1 시나리오이고 이미 끝난 장애 하나만 다룬다. 진행 중인 장애(`ended_at` 이 `null`)와 S3 시나리오는 WBS 2.1에서 추가하고, WBS 5.1에서 실제 응답을 저장한 것으로 바꾼다.

## 변경 이력

| 버전 | 날짜 | 이슈 | 변경 |
|---|---|---|---|
| v0.0.1 | 2026-12-03 | #3 | 최초 작성 |
