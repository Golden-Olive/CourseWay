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

- 로그인 토큰용 `JWT_SECRET`(32자 이상)은 각자 만들어 넣는다. 없으면 로그인과 학생 API가 503을 돌려준다
  ```bash
  python -c "import secrets; print(secrets.token_urlsafe(48))"
  ```
- 이 값을 아는 사람은 아무 학번의 토큰이나 만들 수 있으므로 git·메신저에 올리지 않는다. 각자 로컬 서버를 쓰면 서로 같을 필요가 없고, 배포 서버는 따로 만든 값을 쓴다
- `JWT_EXPIRE_MINUTES`는 토큰 유효 시간(분, 기본 1440 = 하루). 화면 조작이 이 시간만큼 없으면 로그아웃된다. 바꾸면 서버를 재시작한다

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

테이블 40개가 나오면 된다. (26.12.28 수정)

> **주의:** `schema.sql`은 실행할 때마다 `CourseWay_DB`를 지우고 새로 만든다. 들어 있던 데이터도 모두 지워진다.

이미 만든 DB는 데이터를 그대로 두고 `db/migrations/`의 파일만 실행해서 새 표를 추가한다.

```bash
mysql < db/migrations/137_user_roadmaps.sql   # 유저별 로드맵 (user_roadmaps)
```

### 직업·직업 분야 적재 (`app/job_import`)

`input/`의 NCS CSV로 `job_fields`(NCS 대분류)와 `jobs`(NCS 직업)를 채운다. DB를 만든 뒤 `backend/` 폴더에서 실행한다.

```bash
python -m app.job_import             # DB에 직업 및 직업 분야 테이블 채우는 기본 명령어
```

| 옵션                           | 설명                                                      |
| ------------------------------ | --------------------------------------------------------- |
| `--dry-run`                    | DB에 연결하지 않고 개수와 검증 결과만 출력                |
| `--no-llm`                     | 분야 설명을 새로 만들지 않음 (DB에 이미 있는 설명은 유지) |
| `--refresh-field-descriptions` | DB에 있는 분야 설명을 무시하고 전부 다시 생성             |

- 읽는 파일: `ncs_job_titles.csv`(직업), `ncs_job_titles_map.csv`(직업→세분류), `ncs_clpos_unit.csv`(세분류→대분류·중분류)

### 학부·트랙, 과목, 직무 적재 (`app/track_import`, `app/course_import`, `app/duty_import`)

로드맵 배치보다 먼저 있어야 하는 기준 데이터를 원천 파일에서 바로 채운다. 과목이 트랙 코드를 가리키므로 **트랙 → 과목** 순서로 실행한다. 직무는 순서와 무관하다.

```bash
python -m app.track_import    # input/hansung_depts_tracks.csv → departments(9), tracks(26)
python -m app.course_import   # input/courses.json → courses(420), course_tracks, course_sections(1,191)
python -m app.duty_import     # input/ncs_clpos_unit.csv + ncs_ksa_ability_attitude.csv → ncs_duties(676)
```

| 옵션                                                               | 설명                                       |
| ------------------------------------------------------------------ | ------------------------------------------ |
| `--dry-run`                                                        | DB에 연결하지 않고 개수와 검증 결과만 출력 |
| `--csv 경로` (track·duty, duty는 여러 개) / `--json 경로` (course) | 다른 파일을 읽음                           |

- 트랙: CSV의 `group`이 `departments`가 된다(교양·외부/학점인정·미분류 묶음도 학부 행으로 들어감, `tracks.department_id`가 필수라서). `kind`는 트랙→트랙, 학과→학과, 구분·연계전공→기타. `tracks.code`(트랙 코드) 기준으로 갱신해서 학부나 이름이 바뀌어도 같은 행이 유지된다
- 과목: `courses.department_id`는 소속 트랙(트랙·학과만) 학부가 하나면 그 학부, 아니면 NULL. `description`은 최근 학기 계획서의 개요인데 이미 값이 있으면 덮지 않는다(배치가 넣은 요약 유지). 이수구분 → `course_tracks.category`는 `app.batch.base_data`와 같은 규칙. 계획서는 `plan_key` 기준으로 갱신
- 직무: 세분류코드 기준으로 이름·대중소분류를 갱신한다. `description`은 원천이 없어 건드리지 않는다
- `curriculum_courses`(권장 학기)·`course_prerequisites`(선수 과목)는 여기서 채우지 않는다(`app.batch.base_data` 담당)
- 파일에서 빠진 행은 DB에 그대로 남는다
- `app.batch.base_data`는 이제 학부·트랙·과목·직무를 넣지 않아서 '임시학과' 트랙이 생기지 않는다 (권장 학기·선수 과목·과목 설명 요약만 보충)

### 비교과 프로그램 적재 (`app/program_import`)

`input/hsportal_programs_open.csv`로 `programs`(비교과 프로그램)와 `program_competencies`(프로그램별 핵심역량 점수)를 채운다. 다른 테이블과 연결되지 않아 DB를 만든 뒤 아무 때나 실행해도 된다.

```bash
python -m app.program_import
```

| 옵션         | 설명                                       |
| ------------ | ------------------------------------------ |
| `--dry-run`  | DB에 연결하지 않고 개수와 검증 결과만 출력 |
| `--csv 경로` | 다른 CSV 파일을 읽음                       |

- 같은 번호의 프로그램은 갱신하고 새 번호는 추가한다. CSV에서 빠진 프로그램은 DB에 그대로 남는다
- CSV의 한국 시간을 UTC로 바꿔 저장한다. 화면에 보여 줄 때는 9시간을 더한다
- `status_filter`는 수집 시점의 값이다. 지금 모집 중인지는 `apply_start`, `apply_end`로 판단한다

### 직무 공통 능력 적재 (`app/competency_import`)

`input/ncs_common_competency.csv`(NCS 직업기초능력)로 `ncs_competency_areas`(영역 7) → `ncs_competencies`(하위능력 21) → `ncs_competency_elements`(요소 63)를 채운다. 다른 테이블에 기대지 않아 DB를 만든 뒤 아무 때나 실행해도 된다.

```bash
python -m app.competency_import
```

| 옵션         | 설명                                       |
| ------------ | ------------------------------------------ |
| `--dry-run`  | DB에 연결하지 않고 개수와 검증 결과만 출력 |
| `--csv 경로` | 다른 CSV 파일을 읽음                       |

- 코드(영역코드·하위능력코드·요소코드) 기준으로 갱신·추가한다. CSV에서 빠진 행은 DB에 그대로 남는다
- 추천·비교과 연결은 하위능력(`ncs_competencies`) 단위로 한다. 아래 테이블은 스키마만 있고 아직 채우는 코드가 없다

| 테이블                       | 내용                                                        |
| ---------------------------- | ----------------------------------------------------------- |
| `job_ncs_competencies`       | 직업을 먼저 고른 경우: 직업 → 능력 추천 (점수·순위·이유)    |
| `track_set_ncs_competencies` | 트랙 세트·학과를 먼저 고른 경우: 트랙 세트·학과 → 능력 추천 |
| `program_ncs_competencies`   | 비교과 프로그램 ↔ 능력 (점수·이유)                          |
| `roadmap_ncs_competencies`   | 로드맵에 담은 능력 (`source` = `job` / `track_set`)         |
| `roadmap_programs`           | 로드맵에 담은 비교과 (`competency_id` = 추천 근거 능력)     |

### 가상 학생·직무분석 적재 (`app/user_import`)

`input/students_fake.json`(학생 4명)과 `input/job_analysis_fake.json`(같은 학생의 직무분석)으로 사용자 표를 채운다. 학생 API(`/students/*`, `POST /roadmap`)는 이 표를 읽는다.

먼저 `track_import`(전공 코드 → `tracks`), `course_import`(학수번호 → `courses`), `program_import`(비교과 이름 → `programs`)를 실행해 둔다. 전공 코드가 `tracks`에 없으면 적재가 멈춘다. 과목·비교과는 없으면 연결만 비워 둔다(`course_id`, `program_id` NULL).

```bash
python -m app.user_import
```

| 옵션                  | 설명                                                                   |
| --------------------- | ---------------------------------------------------------------------- |
| `--dry-run`           | DB에 연결하지 않고 개수와 검증 결과만 출력                             |
| `--students 경로`     | 다른 학생 JSON 파일을 읽음                                             |
| `--job-analysis 경로` | 다른 직무분석 JSON 파일을 읽음                                         |
| `--password-env 이름` | 초기 비밀번호를 이 환경변수에서 읽음 (기본은 데모 비밀번호 `test1234`) |
| `--reset-password`    | 이미 있는 사용자의 비밀번호도 초기 비밀번호로 바꿈                     |

- 학번(`users.login_id`) 기준으로 갱신·추가하고, 그 학생의 자식 표는 지우고 다시 넣는다. 여러 번 실행해도 결과가 같다
- 비밀번호는 scrypt 해시로만 저장한다. 이미 있는 사용자의 비밀번호는 `--reset-password` 없이는 건드리지 않는다
- 졸업요건 현황(`graduation_requirements`)은 이수 과목에서 계산되는 값이라 저장하지 않는다
- 적재한 학생으로 로그인할 수 있다 (학번 / `test1234`). 로그인 방식은 아래 "로그인과 토큰"

| 테이블 (개인정보)                                                           | 내용                                    |
| --------------------------------------------------------------------------- | --------------------------------------- |
| `users`, `user_tracks`, `user_completed_courses`                            | 계정(비밀번호 해시)·전공·이수 과목·성적 |
| `user_certificates`, `user_programs`                                        | 자격증, 비교과 이수 이력                |
| `user_job_analyses`, `user_competencies`, `user_competency_courses`         | 직무분석 요약, 직무 역량과 근거 과목    |
| `user_common_competencies`                                                  | 공통 역량                               |
| `user_company_matches`, `user_company_requirements`, `user_company_courses` | 추천 기업, 역량 요구 수준, 추천 과목    |
| `companies`                                                                 | 기업 공개 정보 (개인정보 아님)          |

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
3. 입력 데이터가 `backend/input/`에 있어야 한다 (`courses.json`, `ncs_*.csv`). 과목 분야를 붙이려면 `backend/input/fields/field_top.csv`도 필요하다(아래 "과목 분야 연결").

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

| 옵션              | 설명                                                                                                   |
| ----------------- | ------------------------------------------------------------------------------------------------------ |
| `--test`          | 시험 모드. 입력 과목 중 시드 42로 고른 30과목만 처리하고 결과를 `_test` 파일과 `export/sample/`에 저장 |
| `--sample-size N` | `--test`로 고르는 과목 수(기본 30, 시드 42와 선정 규칙은 그대로). 지정하면 자동으로 시험 모드가 됨     |
| `--courses 코드…` | 지정한 과목만 처리(retrieve에 넘김). 자동으로 시험 모드가 되고 `--sample-size`보다 우선                |
| `--from 단계명`   | 이 단계부터 끝까지 실행                                                                                |
| `--only 단계명`   | 이 단계 하나만 실행                                                                                    |
| `--yes`           | assign_fields, judge, verify 전 비용 확인 질문 생략                                                    |

단계 순서: `build_ncs` → `build_courses` → `build_departments` → `make_chunks` → `build_fields` → `assign_fields` → `embed` → `retrieve` → `judge` → `verify` → `aggregate` → `export`
(`run`은 `assign_fields`부터. `build_fields`는 `input/fields/field_top.csv`가 없으면 건너뛰고, `assign_fields`는 field 노드가 없으면 건너뛴다)

- `assign_fields`(과목 분야 판단), `judge`(1단계 판단)와 `verify`(2단계 점검: 근거가 약한 2점 이상 엣지를 낮춤)는 OpenAI 호출 비용이 든다. 각 명령에 `--dry-run`을 붙이면 호출 수와 토큰 규모만 보여 준다. 옵션 없이 `run`을 실행하면 이 단계들 직전마다 같은 규모를 보여 주고 계속할지 묻는다(`--yes`로 생략).
- `embed`, `assign_fields`, `judge`, `verify`는 중간에 끊겨도 같은 명령으로 다시 실행하면 이어서 한다. 나머지 단계는 다시 만들어 덮어쓴다.
- 단계가 실패하면 원인을 고친 뒤 `--from 실패한단계`로 다시 실행한다.

#### 샘플 과목만 돌리기

새 입력으로 몇 과목만 확인하고 싶으면 과목코드를 지정한다. `--courses`를 쓰면 자동으로 시험 모드가 되어 결과가 `_test` 파일과 `export/sample/`에 저장되고 전체 결과는 덮어쓰지 않는다(이전 `_test` 결과는 덮어쓰므로 필요하면 복사해 둔다).

```
python -m app.graph.run --courses V021005 W080026 Y030018
```

- 뼈대(`build_ncs`, `build_courses`, `build_departments`, `make_chunks`)가 새 입력으로 만들어져 있어야 한다. 처음이면 `run_all --courses …`를 쓴다.
- judge와 verify 직전에 호출 수·토큰 규모를 보여 주고 y/N을 묻는다. 시험 모드의 판단 결과는 `work/judge_cache_test.jsonl`, `work/verify_cache_test.jsonl`에 쌓이며, 같은 과목은 다시 돌려도 새 호출이 없다.
- `--test`만 쓰면 코드에 정해진 규칙(전공/기타에서 시드 42로 30과목)으로 고른다. 과목 수는 `--sample-size N`으로 바꾼다(예: `run --sample-size 10`). 같은 시드라서 N을 늘려도 앞서 고른 과목이 그대로 들어간다(N이 30보다 크면 전공/기타 30개 뒤에 다른 구분의 과목이 더해진다). `--courses`를 함께 쓰면 `--courses`가 우선이고 `--sample-size`는 무시된다.

### 트랙·교양·외부·학부 (`build_courses`, `build_departments`)

`courses.json`의 `belongs[].track` 값에 따라 과목의 소속을 세 종류로 나눈다. 목록에 없는 값이 있거나, 같은 `major_code`가 서로 다른 이름·구분으로 나오면 저장하지 않고 오류로 멈춘다.

| `belongs[].track` | 노드               | 엣지(과목 →)      |
| ----------------- | ------------------ | ----------------- |
| `전공/기타`       | `track`            | `course_track`    |
| `교양`            | `liberal_area`     | `course_liberal`  |
| `외부/학점인정`   | `external_program` | `course_external` |

`build_departments`는 `input/hansung_depts_tracks.csv`(열 `group`, `name`, `kind`, `track_code`, `note`)로 `department` 노드와 `dept_track` 엣지(학부 → 트랙)를 만든다.

- `group` 이름이 `…학부`면 `kind`는 `학부`, `…대학`이면 `학부묶음`이다.
- `kind=구분` 행(교양·외부)은 건너뛴다. `group=미분류` 트랙은 학부에 연결하지 않는다(소속을 확인하면 `group`만 고치면 된다).
- 표의 `track_code`가 `track` 노드에 없으면 오류로 멈춘다.

DB의 `tracks`·`course_tracks`는 `app.track_import`·`app.course_import`가 원천 파일(`hansung_depts_tracks.csv`, `courses.json`)로 넣는다 (교양 구분·외부 과정은 kind `기타` 행). 학부는 `track_import`가 `departments`에 넣는다.

### 과목 분야 연결 (`build_fields`, `assign_fields`)

모든 과목이 상위 분야 하나에 속하게 한다. 분야 목록은 사람이 정하고(`input/fields/field_top.csv`), 과목에 분야를 붙이는 일은 LLM(`JUDGE_MODEL`)이 한다.

입력 파일(`backend/input/fields/`, git에는 올라가지 않음)

| 파일                     | 설명                                                                                                                                                                                                           |
| ------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `field_top.csv`          | 분야 목록(확정본). 열: `field_id`, `이름`, `정의`, …, `내 수정`. `내 수정` 칸에 적으면 그 값이 분야 이름이 된다. 분야를 더하거나 빼면 `field_id` 행만 고친다(코드는 그대로)                                    |
| `field_override.csv`     | (선택) 사람이 확정한 과목 분야. 열 `과목코드`, `내 선택(분야 id)`. LLM 결과보다 항상 우선하고 재실행해도 안 덮인다. `output/reports/field_review.csv`의 `내 선택(분야 id)` 칸을 채워 이 이름으로 저장하면 된다 |
| `course_field_draft.csv` | (선택) 정확도 비교용 초안. 있으면 초안과의 일치율과 혼동표를 낸다(초안은 정답이 아니라 비교 기준)                                                                                                              |

```
python -m app.graph.build_fields                              # field 노드 만들기(무료)
python -m app.graph.assign_fields --dry-run                   # 호출 수·토큰만 확인(호출 안 함)
python -m app.graph.assign_fields --sample-size 40            # 시험: 시드 42로 고른 40과목(결과는 _test 파일)
python -m app.graph.assign_fields                             # 전체 과목
python -m app.graph.run_all --only assign_fields              # 파이프라인으로(실행 전 dry-run 보여 주고 y/N)
```

- 과목당 입력은 과목명, 개요 앞 300자, 의미 있는 주차 주제 8개, 개설 학과·트랙·교양/전공이다. 배치 8과목씩 호출한다.
- 판단은 `work/field_cache.jsonl`에 배치마다 이어 쓴다. 캐시 키는 (과목, 모델, 프롬프트 버전, 분야 목록 해시)라서 `field_top.csv`의 id·이름·정의를 바꾸면 자동으로 새로 판단하고, 그대로면 새 호출이 없다. 중간에 끊겨도 같은 명령으로 남은 과목만 한다.
- 끝나면 소속 없는 과목 0개, 과목당 정확히 1개, 한 분야가 전체의 25%를 넘는지, 과목이 없는 분야가 있는지 검사한다. 판단이 빠진 과목이 있으면 오류로 끝내고 일부만 담긴 전체 엣지 파일은 저장하지 않는다(같은 명령을 다시 실행).
- `output/reports/field_review.csv`: 사람이 확인할 과목(신뢰도 하·중, 2순위가 있는 과목, 초안과 다른 과목). 초안과 다른 과목, 신뢰도 낮은 순으로 정렬된다. 시험 모드는 `field_review_test.csv`.
- 결과: `nodes/field.parquet`, `edges/course_field_primary.parquet`(과목 → 분야, `source`가 `llm` 또는 `human`)

### 결과 (`backend/output/`)

- 저장 형식은 **parquet**이다(`pyarrow` 필요, `pip install -r requirements.txt`). 파이썬에서는 `pandas.read_parquet(경로)`나 `app.graph.io_utils.read_rows(경로)`로 읽는다. 열 타입은 `app/helpers/config.py`의 `types`에 정해 두었다.
- 예외: 판단 캐시(`work/judge_cache*.jsonl`, `work/verify_cache*.jsonl`, `work/field_cache.jsonl`)와 임베딩 `work/embeddings/*/ids.jsonl`은 jsonl이다. 캐시는 호출이 끝날 때마다 한 줄씩 이어 써서 중간에 멈춰도 비용이 남아 있어야 하기 때문이다.
- `nodes/`, `edges/`: 노드와 엣지 (parquet). 분야는 `nodes/field.parquet`, `edges/course_field_primary.parquet`
- `export/`: 합친 `nodes.parquet`(type, key, properties)·`edges.parquet`(type, source*type, source, target_type, target, properties)와 `manifest.json` 3개만 저장한다(`--test`는 `export/sample/`). `properties`는 JSON 문자열이라 속성을 열로 보려면 `type`으로 거른 뒤 풀어 쓴다. 예전 버전이 만든 종류별 `nodes*<종류>.parquet`·`edges\_<종류>.parquet`는 더 이상 만들지 않으며 폴더에 남아 있으면 직접 지운다.
- 예전 jsonl 결과를 parquet으로 옮기려면 `python -m app.graph.convert_to_parquet`(원본은 지우지 않고 값을 전부 비교한다). 새로 만들 거면 필요 없다.
- `reports/`: 단계별 리포트 (parquet)
- `work/`: `chunks.parquet`, `candidates*.parquet`, 임베딩과 judge·verify 캐시 등 중간 산출물
- `viz/`: 개발용 그래프 뷰어가 읽는 `graph.json` (아래 `viz_export`로 생성)

## 직업 분석 미리 하기 (warm, 선택) (`app/batch/build_links.py`)

직업마다 직무 → 과목(CRAG) → 트랙 세트 + 추천 이유를 미리 분석해 DB에 저장한다. 로드맵은 만들지 않는다 (요청 때 실시간).
안 돌려도 화면·API에서 직업을 처음 고를 때 똑같이 분석한다 (직업 1개 약 45초, 한 번 분석하면 저장해서 다음부터 바로). 미리 해 두면 그 기다림이 없다.

```bash
python -m app.batch.build_links --job "UI/UX 개발자"   # 직업 1개
python -m app.batch.build_links --graph-only          # 그래프에 있는 직업 전부
python -m app.batch.build_links                       # DB의 직업 전부 (181개면 약 2시간 15분, AI 비용 발생)
```

- 이미 분석한 직업·직무는 다시 돌리지 않는다
- 처음부터 다시 분석하려면 `mysql < db/schema.sql` → 데이터 사전 준비(`python -m app.data_pipeline --from jobs`) 후 실행한다

### 결과

- DB: `job_duties`(직무 찾자마자), `duty_courses`, `job_track_matches`(트랙 세트·학과 전부 + 이유 + 근거)
- 로드맵(`roadmaps`, `roadmap_courses`)은 세트를 고르는 요청이 올 때만 저장된다
- 파일: `output/roadmap/직업이름.json` (직업마다 1개, `/` 같은 글자는 `_`로 바뀜)

## 비교과 추천 (`app/competency`)

직업에 필요한 직업공통능력 영역(최대 3개)과 영역별 비교과 프로그램(최대 15개)을 추천한다 (`GET /extracurricular`).
AI 매칭 2가지를 미리 저장해 둘 수 있다 (선택). 안 해 두면 API가 요청 때 필요한 것만 계산하고 저장한다.

| 매칭                                               | 저장 표                    | 안 해 뒀을 때                               |
| -------------------------------------------------- | -------------------------- | ------------------------------------------- |
| 비교과 프로그램 ↔ 직업공통능력 (하위능력 1~5개)    | `program_ncs_competencies` | 첫 요청 때 안 된 프로그램 전부를 한 번 매칭 |
| 직업 ↔ 직업공통능력 (하위능력 21개 점수·순위·이유) | `job_ncs_competencies`     | 그 직업을 처음 요청할 때 그 직업만          |

```bash
python -m app.competency.build                     # 비교과 매칭 + 직업 전부 (이미 한 것은 건너뜀)
python -m app.competency.build --programs          # 비교과 매칭만
python -m app.competency.build --job "SW 개발자"   # 비교과 매칭 + 직업 1개
python -m app.competency.build --jobs --redo       # 직업 점수 다시 계산
```

- 먼저 필요: `python -m app.job_import`, `python -m app.competency_import`, `python -m app.program_import`
- 직업 근거는 NCS 매핑 파일(`input/ncs_job_titles_map.csv`, `ncs_clpos_unit.csv`)의 직무·능력단위 이름이라, 45초 직업 분석(warm) 없이 계산된다
- 추천(영역·프로그램 고르기)은 AI 없이 저장된 점수로만 한다. 영역 점수 = 영역 안 하위능력 중 가장 높은 직업 점수, 프로그램 점수 = 직업 점수 × 프로그램 점수 (프로그램 쪽 0.4 미만은 안 씀)
- 이수 완료·취득 점수는 로그인 토큰의 학생 기준 (DB `user_programs`, `app.user_import`가 넣음). 프로그램 번호가 같거나 이름이 같으면 이수, 토큰이 없으면 손님

## API 서버 (FastAPI, 8000)

학생용 `frontend`(5173)가 부르는 서버다. 가상환경을 켠 뒤 `backend/` 폴더에서 실행한다.

## 서버 실행 (`app/main.py`)

`backend/` 폴더에서 가상환경을 켠 뒤 실행한다. (DB가 켜져 있고 `.env`가 있어야 한다)

```bash
uvicorn app.main:app --reload --port 8000
```

- 켜지면 http://localhost:8000/health 가 `{"status": "ok"}`를 돌려준다. API 목록은 http://localhost:8000/docs 에서 볼 수 있다.
- `--reload`는 코드를 고치면 서버를 자동으로 다시 켠다.
- 서버는 이 터미널이 켜져 있는 동안만 돌아간다. 끌 때는 `Ctrl+C`.
- 로그인과 학생 API(`/students/*`, `POST /roadmap`)는 DB와 `.env`의 `JWT_SECRET`이 필요하다.
- 로드맵·분야(`/roadmap`, `/fields`)는 DB가, CRAG(`/crag`)는 `.env`의 `OPENAI_API_KEY`가, 검색(`/search`)·상상로드(`/sangsang`)는 둘 다 필요하다. 비교과(`/extracurricular`)는 DB가 필요하고, 키가 없으면 미리 저장된 것만 추천한다. API 목록과 응답은 `docs/CourseWay API 명세서.md`. `.env`에 DB 접속 정보나 키가 없어도 서버는 켜지고, 해당 API만 503을 돌려준다.
- 프론트엔드(`frontend`)는 따로 `npm run dev`로 켠다 (5173)
- 검색 기능은 `python -m app.search.index_build`로 검색 색인(`output/search_index`)을 먼저 만들어 두면 오타·줄임말 검색이 더 잘 된다 (없어도 동작)

### 로그인과 토큰 (`app/auth`)

- `POST /students/login`이 DB `users.password_hash`(scrypt)로 비밀번호를 확인하고 JWT 접근 토큰(HS256)을 준다
- 학생 데이터를 돌려주는 API(`GET /students/me`, `POST /students/courses`, `POST /students/job-analysis`, `POST /roadmap`)는 헤더 `Authorization: Bearer <토큰>`이 필요하다
  - 토큰 없음·만료·위조 401, 본문 학번이 토큰의 학번과 다르면 403
  - 검사는 `app/server/api/deps.py`의 `get_current_student_id`, `ensure_own`
- 새로 학생 데이터를 돌려주는 API를 만들면 같은 두 의존성을 붙인다
- 갱신 토큰은 없다. 만료되면 다시 로그인한다
- 검색·CRAG는 사용자 표(`users`, `user_*`)를 읽지 않는다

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
- `edges/course_element.parquet`, `edges/course_unit.parquet`이 아직 없으면 `work/judge_cache.jsonl`의 2점 이상으로 임시 통합 엣지를 만든다. 어느 쪽을 썼는지는 오른쪽 패널의 범례 아래에 표시된다.

### 화면

| 페이지       | 설명                                                                                                                                       |
| ------------ | ------------------------------------------------------------------------------------------------------------------------------------------ |
| `index.html` | 개요. 왼쪽부터 트랙, 과목 / 통합 영역 / 능력단위, 세분류, 직업 순으로 고정 배치. 능력단위를 클릭하면 요소가 펼쳐지고, 다시 클릭하면 접힌다 |
| `ego.html`   | 상세. 과목·직업·능력단위 하나를 중심으로 과목→요소 판정(점수·근거)까지 그린다. 개요의 상세 패널에서 "상세 그래프 열기"로 들어간다          |

## 데이터 사전 준비 파이프라인 (`app/data_pipeline.py`)

지식그래프 → DB 적재(직업·학부·트랙·과목·직무·직업공통능력·비교과) → 기본 데이터 보충 → 직무 목록 파일 → 검색 색인을 차례로 만든다. 로드맵은 여기서 만들지 않는다 (요청 때 실시간).
DB를 만든 뒤(위 "DB 만들기") `backend/` 폴더에서 실행한다.

```bash
python -m app.data_pipeline --warm              # 전부: 지식그래프 → DB 적재(직업·학부·트랙·과목·직무·직업공통능력·비교과) → 보충 → 직업 미리 분석 + 직업공통능력
python -m app.data_pipeline --warm --yes       # 중간에 사용자 응답 기다리는 거 없이 바로
python -m app.data_pipeline                     # warm 빼고
python -m app.data_pipeline --from jobs --warm  # 지식그래프 빼고
python -m app.data_pipeline --from jobs         # 지식그래프·warm 빼고: DB 적재 + 보충만
```

| 옵션                                                                    | 설명                                                                                                                                               |
| ----------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| `--warm`                                                                | 마지막에 직업 분석 + 직업공통능력 미리 하기 (선택, AI 비용·시간이 큼)                                                                              |
| `--test`                                                                | 테스트 모드: 시험 그래프(과목 30개), base·index 건너뜀(DB 적재는 함), warm은 그 그래프에 있는 직업만                                               |
| `--job`, `--sample N`, `--seed`, `--graph-only`, `--finder`, `--linker` | warm 단계에 그대로 넘김                                                                                                                            |
| `--from 단계`                                                           | 이 단계부터 끝까지 (`graph`, `jobs`, `tracks`, `courses`, `ncs_duties`, `ncs_common`, `programs`, `base`, `duties`, `index`, `warm`, `competency`) |
| `--only 단계`                                                           | 이 단계 하나만 (예: `--only warm --job "SW 개발자"`, `--only competency`)                                                                          |
| `--yes`                                                                 | 지식그래프 단계의 확인 질문(y/N)을 하지 않음                                                                                                       |
| `--dry-run`                                                             | 실행할 명령만 보여 주고 끝                                                                                                                         |

- 단계: `app.graph.run_all` → `app.job_import --no-llm` → `app.track_import` → `app.course_import` → `app.duty_import` → `app.competency_import` → `app.program_import` → `app.batch.base_data` → `app.batch.job_duty_list` → `app.search.index_build` → (선택) `app.batch.build_links` → `app.competency.build`
- 3~7단계(학부·트랙, 과목, 직무, 직업공통능력, 비교과)는 팀원 적재 명령을 그대로 부른다 (AI 없음, `--test`에서도 돈다). 과목이 트랙 코드를 가리키므로 트랙 → 과목 순서
- `base`는 원천 파일에 없는 것만 보충한다: 과목 설명 요약(AI, 캐시), 권장 학기(`curriculum_courses`, 트랙의 학부마다), 선수 과목. 팀원 적재 전에 돌리면 멈추고 안내한다
- 전체 그래프는 input의 모든 과목을 LLM으로 판단해서 비용·시간이 크다 (그래프 단계에서 비용을 보여 주고 y/N을 묻는다)
- 한 단계가 실패하면 거기서 멈추고, 다시 시작할 `--from` 명령을 알려 준다
- warm을 안 해도 된다: 직업을 처음 고를 때 그 자리에서 분석하고(약 45초) 저장한다. warm을 해 뒀으면 저장된 것을 바로 쓴다
- 직업공통능력(competency)도 안 해도 된다: 비교과 추천을 처음 요청할 때 필요한 것만 계산한다. 혼자 돌리려면 `--only competency`

### 중간에 끊겼을 때

DB는 그대로 두고, 끊긴 단계부터 --from으로 다시 실행한다.

서버에서는 처음부터 로그를 남기며 실행한다.

```bash
nohup python -m app.data_pipeline --warm --yes > pipeline.log 2>&1 &
```

1. 어디서 끊겼는지 확인

```bash
grep "=====" pipeline.log | tail -n 1
```

2. 그 단계부터 다시 실행 (예: warm에서 끊긴 경우)

```bash
nohup python -m app.data_pipeline --from warm --warm --yes >> pipeline.log 2>&1 &
```

- --from 뒤에는 끊긴 단계 이름: graph, jobs, tracks, courses, ncs_duties, ncs_common, programs, students, base, duties, index, warm, competency
- --warm은 꼭 유지한다. 빼면 competency(warm보다 앞 단계에서 끊겼으면 warm도)가 빠진다
- 로그는 >>로 이어 쓴다. >는 이전 로그를 덮어쓴다

| 단계       | 다시 실행하면                              |
| ---------- | ------------------------------------------ |
| graph      | 저장된 AI 판단은 재사용하고 남은 것만 호출 |
| DB 적재    | 같은 항목은 갱신 (중복 없음)               |
| base       | 이미 요약한 과목은 캐시 사용               |
| warm       | 분석이 끝난 직업·직무는 건너뜀             |
| competency | 저장된 것은 건너뜀                         |

> **주의:** 다시 실행할 때 db/schema.sql을 돌리지 않는다 (데이터가 전부 삭제됨). output 폴더도 지우지 않는다 (AI 캐시가 사라져 비용이 다시 발생).

### 실패한 작업 확인

warm·competency에서 일부가 실패해도 파이프라인은 끝까지 진행한다. 실패한 항목만 output/logs/failures*날짜*시각.jsonl에 쌓이고, 끝에 건수와 파일 위치가 출력된다 (실패가 없으면 파일을 만들지 않음).

실패한 것만 다시 시도:

```bash
python -m app.data_pipeline --only warm
python -m app.data_pipeline --only competency
```

## 로드맵 테스트 화면 (`tests/combo_viewer.py`, 개발용)

직업으로 시작 / 트랙으로 시작 → 트랙 세트·직업 추천(+ 이유) → 로드맵까지 실제 코드(상상로드 서비스)로 돌려서 브라우저로 본다.
데이터 사전 준비를 한 뒤 `backend/` 폴더에서 실행하면 브라우저가 열린다 (http://localhost:8300).

```bash
python -m tests.combo_viewer --db              # 실제 DB에 저장
python -m tests.combo_viewer --db --no-fill    # 빈 학기 채우기 없이 (AI사용 적어짐)
python -m tests.combo_viewer                   # DB 없이 output/track_combos_test에 임시DB에만 저장
python -m tests.combo_viewer --db --job "SW 개발자" --reset   # 그 직업의 세트·로드맵·직업공통능력을 지우고 다시
```

- 처음에 "직업으로 시작" / "트랙으로 시작"을 고른다
  - 직업으로 시작: 직업 → 직무·과목 → 트랙 세트 + 이유 → 세트를 누르면 로드맵
  - 트랙으로 시작: 트랙 2개 또는 학과 1개 → 직업 추천 + 이유 → 직업을 누르면 로드맵
- 단계마다 걸린 시간이 카드로 보이고, 로드맵이 저장된 것인지 방금 만든 것인지 표시된다
- `--db`면 직업을 분석하거나 고를 때 직업공통능력 영역 3개 + 영역별 비교과도 같이 보인다 (비교과 API와 같은 계산, 처음이면 AI로 계산해서 저장)
- 결과 파일: `output/roadmap/직업이름.json`, `output/roadmap/트랙_세트이름.json`
- 처음 분석하는 직업·처음 만드는 로드맵은 AI 비용이 든다. 끝낼 때는 `Ctrl+C`

### 그래프에서 분석되는 직업 확인

```bash
python -c "from app.repositories.graph_repository import get_graph, NodeType; g=get_graph(); print(sorted(n.name for n in g.nodes.values() if n.type==NodeType.JOB and (g.duties_of_job(n.name) or g.duties_of_required_units(n.name))))"
```
