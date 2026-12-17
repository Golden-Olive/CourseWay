# CourseWay Backend

모든 명령은 `backend` 폴더에서 실행한다. (Git Bash 기준)

## 준비물
- Python 3.11 이상
- MySQL 8.0

## 가상환경
```bash
python -m venv courseway-venv
source courseway-venv/Scripts/activate
pip install -r requirements.txt
```

- macOS/Linux는 `source courseway-venv/bin/activate`
- 끌 때는 `deactivate`

## 환경변수
```bash
cp .env.example .env
```

`.env`는 backend 폴더에 둔다. `.env.example`의 양식대로 `.env`를 작성한다. `.env`는 git에 올라가지 않는다.

## 데이터베이스

### 처음 한 번만
Git Bash에서 `mysql` 명령을 쓸 수 있게 경로를 등록하고, 로그인 정보를 저장한다.

```bash
MYSQL_BIN=$(cygpath -u "$(sc qc MySQL80 | grep BINARY | sed -E 's/.*: "?(.*)\\mysqld\.exe.*/\1/')")
echo "export PATH=\"\$PATH:$MYSQL_BIN\"" >> ~/.bashrc
source ~/.bashrc
which mysql
winpty mysql_config_editor set --login-path=client --user=root --password
```

- 첫 줄은 MySQL 서비스 정보에서 설치 경로를 읽어 온다. 설치 위치가 달라도 그대로 쓰면 된다
- `which mysql`에 경로가 나오면 등록된 것이다
- 서비스 이름이 `MySQL80`이 아니면 `sc query | grep -i mysql`로 이름을 찾아 첫 줄의 `MySQL80`을 바꾼다
- Git Bash에서는 `mysql -p`의 비밀번호 입력이 멈추기 때문에 로그인 정보를 미리 저장해 둔다

### DB 만들기
```bash
mysql < db/schema.sql
mysql -e "SHOW TABLES FROM CourseWay_DB"
```

테이블 17개가 나오면 된다.

> **주의:** `schema.sql`은 실행할 때마다 `CourseWay_DB`를 지우고 새로 만든다. 들어 있던 데이터도 모두 지워진다.

### 직업·직업 분야 적재 (`app/job_import`)
`input/`의 NCS CSV로 `job_fields`(NCS 대분류)와 `jobs`(NCS 직업)를 채운다. DB를 만든 뒤 `backend/` 폴더에서 실행한다.

```bash
python -m app.job_import             # DB에 직업 및 직업 분야 테이블 채우는 기본 명령어
```

| 옵션 | 설명 |
| --- | --- |
| `--dry-run` | DB에 연결하지 않고 개수와 검증 결과만 출력 |
| `--no-llm` | 분야 설명을 새로 만들지 않음 (DB에 이미 있는 설명은 유지) |
| `--refresh-field-descriptions` | DB에 있는 분야 설명을 무시하고 전부 다시 생성 |

- 읽는 파일: `ncs_job_titles.csv`(직업), `ncs_job_titles_map.csv`(직업→세분류), `ncs_clpos_unit.csv`(세분류→대분류·중분류)

## 지식 그래프 구축 (`app/graph`)

### 준비
1. `backend/.env`에 아래 세 값을 적는다. 형식은 `.env.example`을 참고한다.
   ```
   OPENAI_API_KEY=...
   EMBED_MODEL=text-embedding-3-small
   JUDGE_MODEL=gpt-5.4-mini
   ```
2. 패키지를 설치한다.
   ```
   pip install -r requirements.txt
   ```
3. 입력 데이터가 `backend/input/`에 있어야 한다 (`courses.json`, `ncs_*.csv`).

### 공통 설정 파일 (`app/helpers`)
- `app/helpers/config.py`: 입력·출력 폴더 경로(`backend/input`, `backend/output`), 노드·엣지 스키마, 파일 경로 함수.
- `app/helpers/env.py`: `.env`(또는 환경변수)에서 `OPENAI_API_KEY`, `EMBED_MODEL`, `JUDGE_MODEL`을 읽는 함수.
- `app/graph`의 각 단계가 `from app.helpers.config import ...`처럼 불러 쓴다. 그래서 `python -m app.graph.xxx`는 항상 `backend/`에서 실행한다.

### 실행
`backend/` 폴더에서 실행한다.

```
python -m app.graph.run_all     # 뼈대 만들기부터 export까지 전부
python -m app.graph.run         # 뼈대(nodes, edges)는 이미 있다고 보고 embed부터
```

옵션 (두 명령 공통)

| 옵션 | 설명 |
| --- | --- |
| `--test` | 시험 모드. 입력 과목 중 시드 42로 고른 30과목만 처리하고 결과를 `_test` 파일과 `export/sample/`에 저장 |
| `--sample-size N` | `--test`로 고르는 과목 수(기본 30, 시드 42와 선정 규칙은 그대로). 지정하면 자동으로 시험 모드가 됨 |
| `--courses 코드…` | 지정한 과목만 처리(retrieve에 넘김). 자동으로 시험 모드가 되고 `--sample-size`보다 우선 |
| `--from 단계명` | 이 단계부터 끝까지 실행 |
| `--only 단계명` | 이 단계 하나만 실행 |
| `--yes` | judge와 verify 전 비용 확인 질문 생략 |

단계 순서: `build_ncs` → `build_courses` → `make_chunks` → `embed` → `retrieve` → `judge` → `verify` → `aggregate` → `export`
(`run`은 `embed`부터)

- `judge`(1단계 판단)와 `verify`(2단계 점검: 근거가 약한 2점 이상 엣지를 낮춤)는 OpenAI 호출 비용이 든다. 각 명령에 `--dry-run`을 붙이면 호출 수와 토큰 규모만 보여 준다. 옵션 없이 `run`을 실행하면 두 단계 직전마다 같은 규모를 보여 주고 계속할지 묻는다(`--yes`로 생략).
- `embed`, `judge`, `verify`는 중간에 끊겨도 같은 명령으로 다시 실행하면 이어서 한다. 나머지 단계는 다시 만들어 덮어쓴다.
- 단계가 실패하면 원인을 고친 뒤 `--from 실패한단계`로 다시 실행한다.

#### 샘플 과목만 돌리기
새 입력으로 몇 과목만 확인하고 싶으면 과목코드를 지정한다. `--courses`를 쓰면 자동으로 시험 모드가 되어 결과가 `_test` 파일과 `export/sample/`에 저장되고 전체 결과는 덮어쓰지 않는다(이전 `_test` 결과는 덮어쓰므로 필요하면 복사해 둔다).

```
python -m app.graph.run --courses V021005 W080026 Y030018
```
- 뼈대(`build_ncs`, `build_courses`, `make_chunks`)가 새 입력으로 만들어져 있어야 한다. 처음이면 `run_all --courses …`를 쓴다.
- judge와 verify 직전에 호출 수·토큰 규모를 보여 주고 y/N을 묻는다. 시험 모드의 판단 결과는 `work/judge_cache_test.jsonl`, `work/verify_cache_test.jsonl`에 쌓이며, 같은 과목은 다시 돌려도 새 호출이 없다.
- `--test`만 쓰면 코드에 정해진 규칙(전공/기타에서 시드 42로 30과목)으로 고른다. 과목 수는 `--sample-size N`으로 바꾼다(예: `run --sample-size 10`). 같은 시드라서 N을 늘려도 앞서 고른 과목이 그대로 들어간다(N이 30보다 크면 전공/기타 30개 뒤에 다른 구분의 과목이 더해진다). `--courses`를 함께 쓰면 `--courses`가 우선이고 `--sample-size`는 무시된다.

### 결과 (`backend/output/`)
- `nodes/`, `edges/`: 노드와 엣지 (jsonl)
- `export/`: `nodes.jsonl`, `edges.jsonl`, `manifest.json` (`--test`는 `export/sample/`)
- `reports/`: 단계별 리포트
- `work/`: 임베딩과 judge 캐시 등 중간 산출물
- `viz/`: 개발용 그래프 뷰어가 읽는 `graph.json` (아래 `viz_export`로 생성)

## 로드맵 배치 (`app/batch`)
직업마다 직무 → 과목(CRAG) → 기본 로드맵을 만들어 DB에 저장하고, 결과를 JSON 파일로 남긴다.
DB 만들기, 직업 적재, 지식 그래프 구축을 먼저 한 뒤 `backend/` 폴더에서 실행한다.

```bash
python -m app.batch.build_links --job "UI/UX 개발자"   # 테스트: 직업 1개
python -m app.batch.build_links --graph-only          # 그래프에 있는 직업 전부
python -m app.batch.build_links                       # DB의 직업 전부
```

- 이미 분석한 직업은 CRAG를 다시 돌리지 않고 로드맵만 다시 저장한다
- 처음부터 다시 분석하려면 `mysql < db/schema.sql` → `python -m app.job_import --no-llm` 후 실행한다

### 결과
- DB: `job_duties`, `duty_courses`, `roadmaps`, `roadmap_courses`, `job_tracks`
- 파일: `output/roadmap/직업이름.json` (직업마다 1개, `/` 같은 글자는 `_`로 바뀜)
  - 직무 → 과목, 추천 트랙, 학기별 로드맵, CRAG 근거(판정, 웹 검색어, 근거 목록)

### 웹에서 보기
```bash
start tests/roadmap_viewer.html
```

- 브라우저가 열리면 "파일 선택" → `output/roadmap/직업이름.json` 선택 (여러 개 가능)
- 서버·DB 없이 파일만 읽는다

## 지식 그래프 뷰어 (`tools/graph_viewer`, 개발용)

그래프 품질을 눈으로 확인하는 개발용 페이지다. 학생용 `frontend`(5173), FastAPI(8000)와 따로 돌아간다.

### 실행
`backend/` 폴더에서 실행한다.

```
python -m app.graph.viz_export     # output/ 결과로 output/viz/graph.json 만들기
python -m http.server 8100         # 정적 파일 서버 켜기
```

- 브라우저에서 `http://localhost:8100/tools/graph_viewer/`로 접속한다.
- 서버는 이 터미널이 켜져 있는 동안만 돌아간다. 다 보면 `Ctrl+C`로 끈다.
- HTML 파일을 더블클릭(`file://`)으로 열면 `graph.json`을 읽지 못한다. 반드시 서버로 연다.
- 인덱싱 결과가 바뀌면 `viz_export`만 다시 실행하고 브라우저를 새로 고친다.
- `viz_export`는 입력 파일을 읽기만 한다. 인덱싱 중에도 실행할 수 있다.
- `edges/course_element.jsonl`, `edges/course_unit.jsonl`이 아직 없으면 `work/judge_cache.jsonl`의 2점 이상으로 임시 통합 엣지를 만든다. 어느 쪽을 썼는지는 오른쪽 패널의 범례 아래에 표시된다.

### 화면
| 페이지 | 설명 |
| --- | --- |
| `index.html` | 개요. 왼쪽부터 트랙, 과목 / 통합 영역 / 능력단위, 세분류, 직업 순으로 고정 배치. 능력단위를 클릭하면 요소가 펼쳐지고, 다시 클릭하면 접힌다 |
| `ego.html` | 상세. 과목·직업·능력단위 하나를 중심으로 과목→요소 판정(점수·근거)까지 그린다. 개요의 상세 패널에서 "상세 그래프 열기"로 들어간다 |