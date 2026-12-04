# PRISM 작업 규칙

이 저장소는 두 사람이 여러 컴퓨터에서 작업한다. 사람이든 AI 에이전트든 어느 컴퓨터에서 작업하든 이 문서를 따른다.

---

## 1. 문서

- 프로젝트 구현에 관한 문서는 모두 `docs/` 에 둔다.
  - `docs/WBS.md`: 작업 분해와 마일스톤
  - `docs/CONVENTIONS.md`: 이 문서
  - `docs/planning/`: 기획서 스냅샷(버전별로 보존하고 고치지 않는다)
  - `docs/architecture.md`, `docs/adr/`: 설계와 결정 기록
  - `docs/api-contract.md`: API·SSE 스펙 (양식과 버전 규칙은 8절)
  - `docs/db-schema.md`: DB 테이블 스펙 (양식과 버전 규칙은 8절)
- 설계를 바꾸는 PR은 관련 문서도 같은 PR에서 고친다.
- 되돌리기 어렵거나 여러 모듈에 걸치는 설계 결정은 ADR로 남긴다. 작성 기준과 절차는 [adr/README.md](adr/README.md).

## 2. 작업 흐름

모든 작업은 **이슈 → 브랜치 → 커밋 → PR** 순서로 진행한다.

```
1. 이슈 생성        [<TYPE>] <제목>
2. 브랜치 생성      <type>/#<이슈번호>/<이슈제목>
3. 개발·커밋        제목만 간단히
4. PR 생성          [<TYPE>] <이슈제목>
5. 머지 후 브랜치 삭제
```

### 2.1 작업 유형

| 유형 | 언제 | 이슈 제목 | 라벨 | 브랜치 접두어 | 이슈 템플릿 |
|---|---|---|---|---|---|
| FEAT | 새 기능 (WBS 작업) | `[FEAT] ...` | `feature` | `feat/` | `.github/ISSUE_TEMPLATE/feature.md` |
| FIX | 버그 수정 | `[FIX] ...` | `fix` | `fix/` | `.github/ISSUE_TEMPLATE/fix.md` |
| REFACTOR | 동작을 바꾸지 않는 구조 개선 | `[REFACTOR] ...` | `refactor` | `refactor/` | `.github/ISSUE_TEMPLATE/refactor.md` |
| DOCS | 설계·계획·규칙 문서 작성·수정 (코드 변경 없음) | `[DOCS] ...` | `docs` | `docs/` | `.github/ISSUE_TEMPLATE/docs.md` |
| CHORE | 설정·빌드·의존성 등 기능과 무관한 작업 | `[CHORE] ...` | `chore` | `chore/` | `.github/ISSUE_TEMPLATE/chore.md` |
| RELEASE | `dev` 를 `prod` 로 올릴 때 (마일스톤 통과, 데모 버전 확정) | `[RELEASE] ...` | `release` | `release/` | `.github/ISSUE_TEMPLATE/release.md` |
| HOTFIX | `prod` 에서 발견된 문제를 급히 고칠 때 | `[HOTFIX] ...` | `hotfix` | `hotfix/` | `.github/ISSUE_TEMPLATE/hotfix.md` |

RELEASE와 HOTFIX는 분기하는 브랜치와 PR을 보내는 브랜치가 다르다. 절차는 2.7을 따른다.

**이슈와 PR 모두 담당자(assignee)와 라벨을 반드시 지정한다.**
- 담당자: 그 작업을 실제로 하는 사람의 GitHub 계정. 이슈 템플릿의 기본값은 `ydking0911` 이고, 다른 사람이 맡으면 바꾼다.
- 라벨: 위 표의 유형별 라벨. PR은 연결된 이슈와 같은 라벨을 단다.
- GitHub 웹에서 이슈 템플릿을 쓰면 자동으로 채워진다. PR과 `gh` CLI로 만들 때는 직접 지정한다(2.6 예시).

### 2.2 이슈

작업을 시작하기 **전에** 만든다. WBS의 최하위 작업 하나가 FEAT 이슈 하나다.

| 유형 | 본문 섹션 |
|---|---|
| FEAT | 개요(첫 줄에 `WBS: <ID>`) / 구현범위 / 체크리스트 |
| FIX | 개요 / 재현·원인 / 수정범위 / 체크리스트 |
| REFACTOR | 개요 / 변경범위 / 체크리스트 |
| DOCS | 개요 / 작성범위 / 체크리스트 |
| CHORE | 개요 / 작업범위 / 체크리스트 |
| RELEASE | 개요 / 포함범위 / 체크리스트 |
| HOTFIX | 개요 / 재현·원인 / 수정범위 / 체크리스트 |

- 범위 섹션에는 포함하지 않는 것도 `범위 외:` 로 적는다.
- FEAT의 체크리스트에는 [WBS.md](WBS.md)의 해당 작업 완료 기준(DoD)을 그대로 옮긴다.
- FIX는 체크리스트에 재현 테스트 추가를, REFACTOR는 외부 동작 변경 없음을 반드시 넣는다.
- GitHub에서 New issue를 누르면 유형별 템플릿을 고를 수 있다. 템플릿이 각 본문의 원본이다.

### 2.3 브랜치

- 형식: `<type>/#<이슈번호>/<이슈제목>` (`type` 은 `feat`, `fix`, `refactor`, `docs`, `chore`, `release`, `hotfix`)
- 이슈제목은 `[TYPE]` 을 빼고, 공백은 `-` 로 바꾼다. git 브랜치 이름에는 공백을 쓸 수 없다.
  - 예: 이슈 `#3 [FEAT] 인프라 구성` → `feat/#3/인프라-구성`
  - 예: 이슈 `#12 [FIX] Fact 인용 누락 검출 오류` → `fix/#12/Fact-인용-누락-검출-오류`
- 기본 브랜치인 `dev` 에서 분기하고, PR도 `dev` 로 보낸다. `dev` 와 `prod` 에 직접 커밋하지 않는다.
- `prod` 는 데모·발표에 쓰는 안정 버전이다. RELEASE와 HOTFIX PR로만 바뀐다(2.7).
- 셸에서 `#` 이 주석으로 해석되지 않도록 브랜치 이름은 따옴표로 감싼다.

```bash
git switch -c "feat/#3/인프라-구성" dev
```

### 2.4 커밋

- **제목 한 줄만** 쓴다. 본문은 쓰지 않는다.
- 짧고 무엇을 했는지 드러나게 쓴다. 예: `렌즈 YAML 로더 추가`
- **`Co-Authored-By` 줄을 절대 넣지 않는다.** AI 도구가 기본으로 붙이는 경우에도 지운다.
- **커밋하기 전에 이번 변경이 API·DB 스펙을 바꾸는지 확인한다.** 바꾼다면 스펙 문서와 버전을 같은 커밋에서 고친다. 확인 항목과 절차는 8.4.

### 2.5 PR

- 제목: `[<TYPE>] <이슈제목>` (이슈와 같은 유형)
- 본문:

```markdown
## 개요
close #<이슈번호>
<무엇을 왜 바꿨는지>

## 구현내용
- <주요 변경 1>
- <주요 변경 2>

## 체크리스트
- [ ] <이슈 체크리스트 항목과 대응>
- [ ] 테스트 통과 (compose로 실행)
- [ ] API·DB 스펙 변경 여부 확인 (바뀌었으면 스펙 문서와 버전 갱신)
- [ ] 관련 docs 갱신
```

`close #<이슈번호>` 를 넣어 두면 머지할 때 이슈가 자동으로 닫힌다. GitHub에서 만들 때는 PR 템플릿이 자동으로 채워진다(`.github/pull_request_template.md`).

하루 끝에는 열린 PR을 `dev` 에 머지해서 두 사람의 작업을 합친다([WBS.md](WBS.md) 12.8의 "매일 통합"). 하루 안에 끝나지 않는 작업은 이슈를 더 작게 나눈다.

### 2.6 gh CLI 예시

```bash
gh issue create --title "[FEAT] 인프라 구성" --body-file issue.md --assignee ydking0911 --label feature
```

```bash
gh pr create --title "[FEAT] 인프라 구성" --body-file pr.md --base dev --assignee ydking0911 --label feature
```

### 2.7 릴리스와 핫픽스

**RELEASE** 는 `dev` 의 내용을 `prod` 로 올리는 작업이다. 마일스톤을 통과했거나 리허설·데모에 쓸 버전을 확정할 때 한다.

1. `[RELEASE]` 이슈를 만든다. 포함범위에 이번에 올라가는 이슈 번호를 적는다.
2. `dev` 에서 `release/#<이슈번호>/<이슈제목>` 으로 분기한다. 이 브랜치에는 새 기능을 넣지 않고, 릴리스에 필요한 수정(문서, 설정, 데모 fixture 갱신)만 넣는다.
3. PR을 `prod` 로 보낸다. 체크리스트에 compose로 전체를 띄워 확인한 결과를 넣는다.
4. 릴리스 브랜치에 커밋이 있었다면 같은 브랜치로 `dev` 에도 PR을 보내 양쪽을 맞춘다.

**HOTFIX** 는 `prod` 에서 발견된 문제를 `dev` 의 진행 중인 작업과 무관하게 고치는 작업이다. `dev` 에서만 보이는 문제는 FIX로 처리한다.

1. `[HOTFIX]` 이슈를 만든다.
2. `prod` 에서 `hotfix/#<이슈번호>/<이슈제목>` 으로 분기한다.
3. PR을 `prod` 로 보낸다. FIX와 같이 재현 테스트를 넣는다.
4. 같은 브랜치로 `dev` 에도 PR을 보낸다. `dev` 에 반영하지 않으면 다음 릴리스에서 문제가 되살아난다.

```bash
git switch -c "release/#20/M3-기능-완성" dev
```

```bash
gh pr create --title "[RELEASE] M3 기능 완성" --body-file pr.md --base prod --assignee ydking0911 --label release
```

```bash
git switch -c "hotfix/#21/CS-패널-마스킹-누락" prod
```

## 3. 실행 환경

- **호스트에는 Docker만 있으면 된다.** 호스트에 Python 가상환경을 만들지 않는다.
- **빌드, 테스트, 린트, 마이그레이션, 실행은 모두 `docker compose` 를 거친다.** 두 사람의 개발 PC와 예선 현장 노트북은 같은 compose 파일과 같은 이미지를 쓴다. "내 컴퓨터에서는 된다"가 생기지 않게 하는 것이 목적이다.
- 테스트는 앱을 실행하는 것과 같은 이미지에서 돌린다. 테스트 전용으로 다른 베이스 이미지나 다른 의존성 버전을 쓰지 않는다. PR의 "테스트 통과"는 compose로 돌린 결과만 인정한다.
- PR과 `dev`·`prod` 푸시마다 GitHub Actions가 같은 compose로 린트, 포맷 확인, 테스트, health 확인을 돌린다(`.github/workflows/ci.yml`). `.env.example` 을 그대로 `.env` 로 쓰므로 외부 API 키 없이 통과해야 한다. CI에서만 따로 설치하거나 다른 명령으로 돌리지 않는다. 액션은 커밋 SHA로, 러너는 버전으로 고정한다.
- 환경이 컴퓨터마다 달라지지 않도록 버전을 고정한다. 베이스 이미지는 `latest` 가 아닌 버전 태그로 쓰고, 의존성은 잠금 파일(Python, Node 각각)을 커밋한다.
- 예외는 하나다. 프론트엔드 개발 서버(`next dev`)는 개발 중에 호스트의 Node로 띄워도 된다. Windows에서 컨테이너 안 핫 리로드가 느리기 때문이다. 이 예외는 개발 서버에만 해당하고, 프론트엔드의 빌드·테스트·린트는 compose로 한다. 백엔드와 DB는 항상 compose로 띄우며, 통합 확인·리허설·데모는 프론트엔드까지 compose로 실행한 결과만 인정한다.
- 데이터는 Postgres(pgvector) 하나에 둔다. 별도 벡터DB·Redis·메시지 큐는 쓰지 않는다(기획서 D6).
- LLM 호출은 반드시 `prism.infrastructure.llm` 을 거친다. 이 모듈이 프로바이더 추상화 레이어다(기획서 D7). 다른 코드에서 LLM SDK를 직접 부르지 않고, `application` 은 포트로만 LLM을 쓴다(9절).
- 새 의존성은 해당 서비스의 Dockerfile/의존성 파일에 추가하고 이미지를 다시 빌드한다. 컨테이너 안에서 임시로 `pip install`, `npm install` 한 것은 결과로 인정하지 않는다.
- 줄바꿈은 LF로 통일한다(`.gitattributes`). Windows에서 작업해도 셸 스크립트가 CRLF로 커밋되면 안 된다.
- 경로·시간대는 Linux 기준으로 쓴다. 코드에 Windows 경로를 넣지 않고, 시간대는 `Asia/Seoul` 을 명시한다.

### 포트와 네트워크

- 서비스 간 통신(프론트엔드 ↔ 백엔드 ↔ DB)은 compose 내부 네트워크로 한다. DB는 호스트 포트를 열지 않는다.
- 호스트 포트를 여는 것은 프론트엔드와 백엔드 API뿐이다. 바인딩 주소와 포트는 `.env` 로 정하고 기본은 `127.0.0.1` 이다.

### 새 컴퓨터에서 시작하기

```bash
git clone https://github.com/ydking0911/prism.git
```

```bash
cp .env.example .env
```

```bash
docker compose up --build
```

실행 절차의 원본은 README의 "실행 방법"이다. 두 사람 모두 README만 보고 전체를 띄울 수 있어야 한다([WBS.md](WBS.md) 12.8). 절차가 바뀌면 README를 같은 PR에서 고친다.

### 백엔드 이미지

- 빌드 컨텍스트는 저장소 루트다. 소스, 테스트, 주제 팩, 테스트가 대조하는 파일(`.env.example`, `compose.yaml`, 두 스펙 문서)을 이미지에 복사한다. 코드를 바꾸면 이미지를 다시 빌드한다.
- 테스트, 린트, 레이어 검사는 `api` 서비스로 실행한다. 레이어 검사는 테스트에 들어 있다.

```bash
docker compose run --rm api pytest
```

```bash
docker compose run --rm api ruff check
```

- 의존성은 `backend/pyproject.toml` 에 추가하고 잠금 파일을 다시 만든 뒤 이미지를 빌드한다.

```bash
docker compose run --rm -v ./backend:/app/backend api uv lock
```

## 4. 환경 변수와 시크릿

### 파일

- 환경 변수 파일은 저장소 루트의 `.env` 하나다. 서비스별로 `.env` 를 따로 만들지 않고, compose가 이 파일을 읽어 각 컨테이너에 넘긴다.
- `.env` 는 커밋하지 않는다. `.env.example` 은 커밋하고, **코드가 읽는 모든 키**를 담는다. 시크릿이 아닌 값은 바로 쓸 수 있는 기본값을 적고, 시크릿은 값을 비워 둔다. 키마다 한 줄 주석으로 용도를 적는다.
- 새 컴퓨터에서는 `.env.example` 을 `.env` 로 복사하고 시크릿만 채우면 전체가 떠야 한다.
- DB 비밀번호(`POSTGRES_PASSWORD`)는 시크릿으로 보지 않고 `.env.example` 에 개발용 기본값을 둔다. DB가 compose 내부 네트워크에서만 닿고, 값이 비어 있으면 복사만 해서는 테스트가 돌지 않기 때문이다.
- 외부 API 키(`EMBEDDING_API_KEY`, `LLM_API_KEY`)는 비워 둘 수 있다. 비어 있으면 그 키를 쓰는 기능만 건너뛰고, 건너뛴 사실을 출력한다. 명령 전체가 그 키에 달려 있으면 아무것도 하지 않고 종료 코드 1로 끝난다. 키 이름 자체가 `.env` 에 없으면 다른 키와 마찬가지로 멈춘다.
- 컴퓨터 간 `.env` 공유는 git이 아닌 비밀번호 관리자 등 별도 수단으로 한다.

### 이름

- 키는 대문자 snake_case로 쓰고, 영역을 접두어로 붙인다: `POSTGRES_`, `LLM_`, `EMBEDDING_`, `API_`, `WEB_`.
- 브라우저에 노출되는 프론트엔드 변수만 `NEXT_PUBLIC_` 으로 시작한다. 이 접두어가 붙은 값은 빌드 결과물에 그대로 들어가므로 **시크릿을 절대 넣지 않는다.**

### 코드에서의 사용

- 백엔드는 환경 변수를 `prism.infrastructure.config` 한 곳에서만 읽는다. 다른 코드에서 `os.environ` 을 직접 부르지 않는다. `domain` 과 `application` 은 필요한 값을 인자로 받는다(9.3).
- 설정은 Pydantic 설정 클래스 하나로 정의하고 서버가 뜰 때 검증한다. 필요한 키가 없거나 형식이 틀리면 키 이름을 알려 주고 바로 종료한다. 기본값으로 조용히 넘어가지 않는다.
- 시크릿에는 코드 기본값을 두지 않는다. 시크릿이 아닌 설정의 기본값은 `.env.example` 과 설정 클래스가 같아야 한다.
- 프론트엔드도 환경 변수를 읽는 파일을 하나로 정하고 나머지 코드는 그 파일에서 가져다 쓴다.

### 환경 변수 대상

- 환경 변수는 **실행 환경마다 달라지는 값**에만 쓴다: 접속 주소와 포트, API 키, LLM 제공자와 모델 이름.
- 렌즈 가중치, Fact 유형, 공개 등급 표, 마스킹 규칙처럼 **동작을 정하는 값**은 환경 변수가 아니라 `topic_packs/` 의 설정 파일에 둔다. 버전 관리가 되어야 하고 두 사람의 결과가 같아야 하기 때문이다.
- 코드에서 환경 이름(개발, 데모 등)으로 분기하지 않는다. 환경마다 다르게 동작해야 하는 것은 각각의 키로 만든다.

### 키 추가·변경

- 키를 추가·삭제·변경하는 커밋은 `.env.example`, 설정 클래스, 이 키를 쓰는 compose 파일을 함께 고친다.
- `.env.example` 의 키 목록이 설정 클래스의 필드와 compose 파일이 읽는 키를 합친 것과 같은지 테스트로 확인한다(`backend/tests/unit/infrastructure/test_config.py`).
- 키가 바뀌면 PR 본문에 적는다. 상대방이 자기 `.env` 를 고쳐야 하기 때문이다.

### 시크릿

- API 키·토큰은 `.env` 에만 둔다.
- 시크릿을 코드, 로그, 이슈, PR 본문, 커밋 메시지, 데모 fixture, 테스트 fixture에 쓰지 않는다. 서버가 뜰 때 설정을 로그로 남긴다면 시크릿 값은 가린다.
- **테스트는 시크릿 없이 통과해야 한다.** 단위 테스트는 가짜 포트를 쓰고, LLM이 필요한 통합 테스트는 저장해 둔 응답을 재생한다(9.5). `.env.example` 을 그대로 복사한 상태에서 테스트 전체가 돌아야 한다.
- 시크릿이 커밋이나 로그에 들어간 것을 발견하면 지우는 것으로 끝내지 않고 그 키를 폐기하고 새로 발급한다. 저장소가 공개이므로 한 번 올라간 값은 노출된 것으로 본다.

## 5. 데이터

- 저장소에 넣는 운영 데이터는 합성 데이터뿐이다(기획서 8장). 실제 운영 데이터는 익명화했더라도 사용 여부가 정해지기 전에는 커밋하지 않는다(기획서 오픈 이슈 #3).
- 합성 데이터에 실제 사람 이름, 실제 호스트명, 실제 고객사 이름을 쓰지 않는다.

## 6. DB 설계 원칙

실제 테이블 정의는 [db-schema.md](db-schema.md)에 두고, 여기에는 모든 테이블이 따르는 규칙만 적는다.

### 이름

- 테이블은 snake_case 복수형으로 쓴다(`facts`, `chunks`, `lenses`). 컬럼은 snake_case로 쓰고 `id` 외의 약어는 쓰지 않는다.
- 제약과 인덱스 이름: 인덱스 `ix_<테이블>_<컬럼>`, 유일 `uq_<테이블>_<컬럼>`, 외래 키 `fk_<테이블>_<참조테이블>`, 검사 `ck_<테이블>_<내용>`.

### 키와 공통 컬럼

- 기획서가 식별자를 정해 둔 테이블은 그 값을 기본 키로 쓴다(`fact_id`, `incident_id`, `lens_id`, 타입은 `text`). API에 나가는 ID와 DB의 키가 같아야 추적이 쉽다. 그런 식별자가 없는 테이블은 `id bigint generated always as identity` 를 쓴다.
- 외래 키 컬럼의 이름은 참조하는 기본 키와 같게 쓴다. 외래 키는 반드시 제약으로 선언하고 `ON DELETE` 동작을 명시한다.
- 모든 테이블에 `created_at`, `updated_at` 을 둔다. 타입은 `timestamptz`, `NOT NULL`, 기본값 `now()`.
- 시각은 `timestamptz` 로 저장하고(UTC), 화면에 보여줄 때 `Asia/Seoul` 로 바꾼다. 시간대 없는 `timestamp` 는 쓰지 않는다.

### 컬럼

- 컬럼은 기본적으로 `NOT NULL` 이다. NULL을 허용하면 그 이유를 스펙 문서의 설명에 적는다.
- **공개 등급 컬럼(`visibility`)은 `NOT NULL` 이고 기본값을 두지 않는다.** 등급을 빠뜨린 행은 저장에 실패해야 한다. 기본값이 있으면 누락이 조용히 공개로 처리될 수 있다.
- 정해진 값만 들어가는 컬럼은 `text` + `CHECK` 제약으로 만든다. Postgres `enum` 타입은 값 변경이 번거로워 쓰지 않는다.
- `jsonb` 는 주제 팩마다 구조가 달라지는 것(Fact의 `values`, 렌즈 설정)에만 쓴다. 필터나 조인에 쓰는 값은 컬럼으로 꺼낸다.
- 임베딩 컬럼의 차원은 임베딩 모델에 맞춰 고정한다. 모델을 바꾸면 마이그레이션으로 처리한다.

### 변경과 접근

- 스키마는 **Alembic 마이그레이션 파일로만** 바꾼다. DB에 직접 DDL을 실행하지 않는다.
- `dev` 에 머지된 마이그레이션 파일은 고치지 않는다. 바꿀 것이 있으면 새 마이그레이션을 추가한다.
- 마이그레이션은 compose로 실행하고, 백엔드 컨테이너가 뜰 때 최신 리비전까지 적용한다.
- 마이그레이션 파일은 ORM 모델을 먼저 고친 뒤 아래 명령으로 만들고, 만들어진 파일을 읽어 보고 커밋한다. 리비전 ID는 네 자리 순번이다(`0001`, `0002`).

```bash
docker compose run --rm -v ./backend/migrations/versions:/app/backend/migrations/versions api alembic revision --autogenerate --rev-id 0002 -m "<설명>"
```

- DB 접근은 SQLAlchemy(비동기)로 한다. ORM 모델이 테이블 정의의 원본이고 `infrastructure/db` 에만 둔다(9.4). 직접 쓴 SQL은 벡터 검색처럼 ORM으로 표현하기 어려운 경우에만 쓰고 한 모듈에 모은다.
- DB는 하나다. 목적별로 DB나 스키마를 나누지 않는다(기획서 D6).

## 7. 인터페이스 원칙

실제 엔드포인트와 이벤트 정의는 [api-contract.md](api-contract.md)에 두고, 여기에는 모든 인터페이스가 따르는 규칙만 적는다.

### 공통

- 프론트엔드와 백엔드 사이는 REST(JSON)와 SSE 두 가지만 쓴다. 경로는 `/api` 로 시작하고, 리소스 이름은 소문자 복수형으로 쓴다(`/api/incidents/{incident_id}/lenses`).
- **JSON 필드는 snake_case** 로 쓴다. 백엔드와 프론트엔드가 같은 이름을 쓰고, 중간에서 이름을 바꾸는 변환 계층을 두지 않는다.
- ID는 문자열이고 DB의 키와 같은 값이다(`F-INC0123-07`). 프론트엔드는 ID를 쪼개서 해석하지 않는다.
- 시각은 시간대가 붙은 ISO 8601 문자열로 주고받는다(`2026-12-01T14:02:00+09:00`).
- 값이 없는 필드는 생략하지 않고 `null` 로 보낸다. 목록은 비어 있어도 `[]` 로 보낸다.
- 목록 응답은 배열을 바로 반환하지 않고 `{"items": [...]}` 로 감싼다.

### 오류

- HTTP 상태 코드는 의미대로 쓴다(400 잘못된 요청, 404 없음, 422 검증 실패, 500 서버 오류).
- 오류 본문의 형식은 하나다. `code` 는 대문자 snake_case이고 프론트엔드는 `code` 로 분기한다. `message` 는 사람이 읽는 설명이다.

```json
{ "error": { "code": "LENS_NOT_FOUND", "message": "렌즈를 찾을 수 없습니다.", "detail": { "lens_id": "cs_reply" } } }
```

### SSE

- 이벤트 이름은 snake_case로 쓰고, `data` 는 JSON 객체 하나다.
- 모든 이벤트에 `lens_id` 와 렌즈별로 1씩 늘어나는 `seq` 를 넣는다. 프론트엔드는 이 둘로 패널과 순서를 정한다.
- 스트림 중간의 오류도 이벤트로 보내고, 스트림은 반드시 종료 이벤트로 끝낸다. 연결이 그냥 끊기는 것을 정상 종료로 쓰지 않는다.
- 계약 문서에 없는 이벤트는 보내지 않는다. 화면에 나가는 문장은 검사를 통과한 것만 보낸다(기획서 4.4).

### 원본과 변경

- 요청·응답·이벤트의 구조는 Pydantic 모델로 정의하고, 모든 엔드포인트에 응답 모델을 지정한다. `domain` 과 `interfaces` 의 이 모델들이 계약의 원본이다(9.4).
- 계약을 바꾸는 PR은 Pydantic 모델, Mock SSE fixture, 스펙 문서, 버전을 같은 PR에서 고친다.
- M1(설계 동결) 이후에 계약이 흔들리면 프론트엔드가 아니라 백엔드가 맞춘다([WBS.md](WBS.md) 12.8).

## 8. 스펙 문서

API 스펙([api-contract.md](api-contract.md))과 DB 스펙([db-schema.md](db-schema.md))은 WBS 1.1에서 처음 쓰고, 그 뒤로는 아래 규칙으로 관리한다. 코드와 스펙 문서가 다르면 버그로 본다.

### 8.1 문서 머리말

두 문서 모두 맨 위에 아래 표를 둔다. 이 표만 보고 문서가 최신인지 알 수 있어야 한다.

```markdown
| 항목 | 값 |
|---|---|
| 버전 | v0.0.1 |
| 최종 수정일 | 2026-12-03 |
| 코드 기준 | FastAPI `version` = 0.0.1 |
```

- API 스펙의 "코드 기준"은 FastAPI 앱의 `version` 값이다. 문서 버전과 항상 같아야 하고, 실행 중인 서버의 `/openapi.json` 에서 확인할 수 있다. Mock SSE fixture에도 같은 값을 `contract_version` 으로 넣는다.
- DB 스펙의 "코드 기준"은 Alembic의 최신 리비전 ID다. `alembic heads` 결과와 같아야 한다.

### 8.2 버전

- 두 문서는 각각 따로 버전을 가진다. 처음 쓸 때 `v0.0.1` 이다.
- 세 번째 자리는 **기존 사용처가 깨지지 않는 변경**에 올린다. 선택 필드·이벤트·NULL 허용 컬럼·인덱스 추가, 설명과 예시 수정이 해당한다.
- 두 번째 자리는 **기존 사용처가 깨지는 변경**에 올리고 세 번째 자리를 0으로 돌린다. 필드·컬럼·엔드포인트의 삭제, 이름이나 타입 변경, 선택을 필수로 바꾸는 것, 의미 변경이 해당한다.
- 첫 번째 자리는 M4(데모 동결)에서 `v1.0.0` 으로 올린다. 그 뒤의 변경은 HOTFIX로만 한다.
- 버전을 올릴 때마다 문서 맨 아래 변경 이력 표에 한 줄을 추가한다.

```markdown
| 버전 | 날짜 | 이슈 | 변경 |
|---|---|---|---|
| v0.1.0 | 2026-12-05 | #7 | `sentence` 이벤트의 `facts` 를 `fact_ids` 로 변경 |
| v0.0.1 | 2026-12-03 | #2 | 최초 작성 |
```

### 8.3 양식

**API 스펙은 제목을 3단계로 나눈다.**

1. `##` 영역 (장애, 렌즈, 스트림 등)
2. `###` 엔드포인트 또는 이벤트 하나 (`GET /api/incidents/{incident_id}`, `event: sentence`)
3. `####` 요청, 응답, 오류, 예시

**필드 표에는 depth 열을 둔다.** 최상위 필드가 1이고, 객체나 배열 안으로 한 단계 들어갈 때마다 1씩 늘어난다. 필드 이름은 부모부터 점으로 이어 쓰고, 배열의 원소는 `[]` 로 표시한다. 중첩된 필드를 따로 떨어진 표로 나누지 않는다.

```markdown
| depth | 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|---|
| 1 | lens_id | string | Y | 렌즈 ID |
| 1 | seq | integer | Y | 렌즈별 순번 |
| 1 | sentence | object | Y | 문장 하나 |
| 2 | sentence.section | string | Y | 출력 스키마의 섹션 이름 |
| 2 | sentence.text | string | Y | 슬롯 채움과 마스킹이 끝난 문장 |
| 2 | sentence.citations | array | Y | 인용 목록 |
| 3 | sentence.citations[].fact_id | string | Y | 인용한 Fact의 ID |
```

**DB 스펙은 테이블마다 `##` 제목 하나와 컬럼 표 하나를 둔다.** 표의 열은 컬럼, 타입, NULL, 기본값, 제약, 설명이다. `jsonb` 컬럼의 내부 구조는 같은 depth 표 형식으로 바로 아래에 적는다.

### 8.4 커밋 전 스펙 확인

사람이든 AI 에이전트든 커밋하기 전에 스테이징된 변경을 보고 아래에 해당하는지 확인한다.

```bash
git diff --staged --stat
```

| 바뀐 것 | 해야 할 일 |
|---|---|
| 엔드포인트의 경로·메서드, 요청·응답 Pydantic 모델(API로 나가는 `domain` 객체 포함), SSE 이벤트의 종류·필드, 오류 코드 | `api-contract.md` 수정, 버전 올림, FastAPI `version` 과 Mock fixture의 `contract_version` 을 같은 값으로 수정 |
| ORM 모델, Alembic 마이그레이션 파일 | `db-schema.md` 수정, 버전 올림, 머리말의 리비전 ID 수정 |
| 위에 해당하지 않음 | 스펙 문서를 건드리지 않는다 |

- 스펙 변경과 스펙 문서 수정은 같은 커밋에 넣는다. "문서는 나중에"로 나누지 않는다.
- 스펙이 바뀌었는지 확신이 없으면 바뀐 것으로 보고 문서와 대조한다.
- PR 체크리스트의 "API·DB 스펙 변경 여부 확인" 항목은 이 확인을 했다는 뜻이다.

## 9. 레이어와 코드 구조

백엔드 코드는 네 레이어로 나눈다. 코드를 어디에 두는지는 DDD를 따르고, 어떻게 쓰는지는 TDD를 따른다. 둘 다 2명이 2주 안에 지킬 수 있는 수준으로만 적용한다. 프론트엔드의 폴더 구조는 WBS 4.1에서 정한다.

### 9.1 레이어

| 레이어 | 담는 것 | 쓸 수 있는 것 |
|---|---|---|
| `domain` | 사실, 렌즈, 문장에 관한 규칙. 슬롯 채움, 검사, 마스킹, 공개 등급 필터, 출처 충돌 판정 | 표준 라이브러리와 Pydantic만. I/O, DB, LLM, 프레임워크는 금지 |
| `application` | 유스케이스. 도메인 규칙과 포트를 순서대로 엮는다 | `domain` |
| `infrastructure` | 포트의 구현. DB, LLM, 임베딩, 주제 팩 로더 | `domain`, `application` 의 포트 정의, 외부 라이브러리 |
| `interfaces` | 바깥과 닿는 곳. HTTP 라우터, SSE, CLI | `application`, `domain` |

**의존은 한 방향으로만 흐른다.** `interfaces → application → domain ← infrastructure`. `domain` 은 다른 레이어를 import하지 않고, `application` 은 `infrastructure` 와 `interfaces` 를 import하지 않는다. `application` 이 바깥 기능을 쓸 때는 포트(Protocol)로 받는다.

이 규칙은 `import-linter` 로 검사하고 테스트와 함께 compose에서 돌린다(설정은 `backend/pyproject.toml`). 위반하면 테스트 실패로 처리한다.

### 9.2 폴더와 파일

레이어 바로 아래는 **기술 종류가 아니라 도메인 개념**으로 나눈다.

```
backend/src/prism/
  domain/
    fact/              fact.py  schema.py  value.py  conflict.py  repository.py
    lens/              lens.py  selection.py
    rendering/         sentence.py  slot.py  verifier.py  masking.py
  application/
    ingest_records.py  extract_facts.py  select_lens_facts.py
    render_lens.py  run_lenses.py  supplement_evidence.py  ports.py
  infrastructure/
    config.py  db/  llm/  embedding/  tokenizer/  topic_pack/
  interfaces/
    http/  sse/  cli/
backend/tests/
  unit/domain/  unit/application/  integration/  contract/
```

위 파일 이름은 출발점이다. 구현하면서 바뀌어도 되지만 아래 규칙은 지킨다.

- **파일 하나에 개념 하나.** `domain` 의 파일 이름은 명사(`verifier.py`), `application` 은 동사로 시작하는 유스케이스 이름(`render_lens.py`)이다.
- **`application` 은 유스케이스 하나가 파일 하나이고, 파일의 공개 함수는 하나다.** 파일 목록이 곧 시스템이 하는 일의 목록이 된다.
- `models.py`, `services.py`, `utils.py`, `helpers.py`, `common.py` 같은 이름의 파일을 만들지 않는다. 둘 곳이 애매한 함수는 그 함수가 다루는 개념의 파일에 둔다.
- 새 도메인 개념이 생기면 `domain/` 아래에 폴더를 만든다. 기존 폴더에 관계없는 파일을 끼워 넣지 않는다.
- 주제 팩마다 달라지는 것(Fact 유형, 렌즈 정의, 값별 공개 등급 표)은 코드가 아니라 `topic_packs/` 의 설정 파일에 둔다. 주제 이름이 코드의 분기 조건에 나오면 안 된다.

### 9.3 함수와 공개 범위

- 패키지의 `__init__.py` 가 그 패키지의 공개 목록이다. 다른 패키지는 여기에 나온 이름만 import한다(`from prism.domain.fact import Fact`). 패키지 안쪽 파일을 직접 import하지 않는다.
- 파일 밖에서 쓰지 않는 함수와 클래스는 이름을 `_` 로 시작한다.
- **`domain` 의 함수는 순수 함수로 쓴다.** 같은 입력에 같은 출력을 내고 바깥 상태를 읽거나 바꾸지 않는다. 현재 시각, 난수, 설정값도 인자로 받는다.
- `application` 의 함수는 필요한 포트를 인자로 받는다. DI 프레임워크나 전역 객체를 쓰지 않는다. 포트를 실제 구현과 묶는 일은 `interfaces` 의 진입점 한 곳에서 한다.
- 파이프라인 단계는 `상태 → 상태` 함수로 쓴다(기획서 D4). 단계가 다른 단계를 직접 부르지 않고, 순서는 `run_lenses.py` 한 곳에서 정한다.
- 모든 공개 함수에 타입 힌트를 쓴다. 함수가 화면 한 장(약 40줄)을 넘으면 나눌 수 있는지 본다.

### 9.4 모델

같은 개념에 모델을 필요 이상으로 만들지 않는다.

- **도메인 객체는 Pydantic 모델로 쓴다.** `domain` 에서 허용하는 외부 라이브러리는 Pydantic 하나다.
- API 요청·응답과 SSE 이벤트는 `interfaces` 에 Pydantic 모델로 정의하되, 내용이 도메인 객체와 같으면 도메인 객체를 그대로 쓴다. 화면 전용 필드가 필요할 때만 따로 만든다.
- ORM 모델은 `infrastructure/db` 에만 둔다. ORM 객체는 리포지토리 밖으로 나가지 않고, 리포지토리가 도메인 객체로 바꿔서 돌려준다.
- 리포지토리의 인터페이스(Protocol)는 `domain` 에, 구현은 `infrastructure/db` 에 둔다.

### 9.5 테스트

- **`domain` 은 TDD로 쓴다.** 실패하는 테스트를 먼저 쓰고, 통과시키고, 정리한다. WBS의 완료 기준이 테스트 케이스의 출발점이다(예: "일부러 넣은 위반 문장 100% 차단").
- `application` 은 포트를 가짜 구현으로 바꿔서 테스트한다. 실제 LLM이나 DB를 부르지 않는다.
- `infrastructure` 는 `integration/` 에서 compose의 실제 Postgres로 테스트한다. LLM 호출은 저장해 둔 응답으로 재생한다.
- `contract/` 는 API 응답과 SSE 이벤트가 [api-contract.md](api-contract.md), Mock fixture와 같은 구조인지 확인한다.
- 프롬프트의 품질과 화면은 TDD 대상이 아니다. 프롬프트는 기획서 9장의 지표로, 화면은 fixture 재생으로 확인한다.
- 테스트 파일은 대상 파일과 같은 경로에 둔다. `domain/rendering/verifier.py` 의 테스트는 `tests/unit/domain/rendering/test_verifier.py` 다.
- 테스트 이름에는 상황과 기대 결과를 쓴다(`test_슬롯_밖에_숫자가_있으면_차단한다`).
