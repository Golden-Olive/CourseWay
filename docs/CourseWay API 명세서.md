# CourseWay API 명세서
## 로드맵 API

| 상태     | 요청                                                           | 응답                                                                       |
| -------- | -------------------------------------------------------------- | -------------------------------------------------------------------------- |
| 비로그인 | `GET /roadmap?job=직업이름`                                    | 전 학기를 DB 기본 로드맵으로                                               |
| 로그인   | `POST /roadmap` 본문 `{"studentId": "학번", "job": "직업이름"}` | 들은 학기는 `input/students_fake.json` 과목 그대로, 그 뒤 학기는 DB 로드맵 |

- 이미 들은 과목은 남은 학기에서 빼고, 지난 학기에 배치됐지만 듣지 않은 과목은 넣지 않는다
- 학기의 `taken`으로 들은 학기인지 구분한다. 직무(`ncs_coverage`)와 추천 트랙(`tracks`)은 DB 값이다
- 분석하지 않은 직업이면 둘 다 분석을 시작하고 202를 준다

## 직업별 필요한 직무 API

| 상태         | 요청                                 | 응답                                                                              |
| ------------ | ------------------------------------ | --------------------------------------------------------------------------------- |
| 공통         | `GET /roadmap/duties?job=직업이름`   | `{"job": "직업이름", "duties": [{"code", "name", "title_count"}]}` 대표 직무 순서 |
| 저장 전      | `GET /roadmap/duties?job=직업이름`   | 200, `duties`는 빈 목록 (표가 없거나 아직 저장하지 않음, 서버는 안 깨짐)           |
| 없는 직업    | `GET /roadmap/duties?job=없는직업`   | 404 `{"detail": "직업을 찾을 수 없습니다: 없는직업"}`                             |
| 직업 빠짐    | `GET /roadmap/duties`                | 422 FastAPI 기본 검증 오류                                                        |
| DB 설정 없음 | `GET /roadmap/duties?job=직업이름`   | 503 `backend/.env`에 DB 접속 정보가 없음                                          |

응답 예시

```json
{
  "job": "SW 개발자",
  "duties": [
    {"code": "20010201", "name": "SW아키텍처", "title_count": 5},
    {"code": "20010202", "name": "응용SW엔지니어링", "title_count": 5},
    {"code": "20010208", "name": "시스템SW엔지니어링", "title_count": 4}
  ]
}
```

- 로그인 여부와 상관없이 같은 값이다. 진로로드맵 옆에 "이 직업에 필요한 직무"로 보여 준다
- 로드맵 API(`GET /roadmap?job=`)와 같은 직업 이름을 그대로 넘기면 된다
- 값은 배치가 미리 DB에 저장한 것을 읽기만 한다. 계산·AI 호출이 없다
- 로드맵 API 코드(`routers/roadmap.py`)는 건드리지 않고 파일을 따로 두었다

### 데이터 출처

- `backend/input/ncs_job_titles_map.csv`: NCS 직책(원래직책명)마다 직업코드와 세분류(직무)를 이어 둔 표
- 한 직업에 같은 직무의 직책이 여러 개 묶여 있으면 그 직무가 대표 직무다
  - `title_count` = 그 직업으로 묶인 그 직무의 직책 수, 많은 순서로 정렬 (같으면 세분류 코드 순서)
- AI를 부르지 않아서 비용이 없다
- 현재 결과: 직업 181개, 직업-직무 연결 542개, 직업당 1~9개 (평균 3개), 직무가 1개뿐인 직업 25개

### 저장 (backend 폴더에서)

| 목적                     | 명령                                                     |
| ------------------------ | -------------------------------------------------------- |
| 확인용 파일만 만들기     | `python -m app.run_pipeline --only duties`               |
| DB에도 저장              | `python -m app.run_pipeline --only duties --save-duties` |
| 표 만들기 SQL(제안) 보기 | `python -m app.batch.job_duty_list --show-ddl`           |
| 테스트                   | `python -m unittest tests.test_job_duty_list -v`         |

- 전체 파이프라인 순서: graph → jobs → base → duties → index → batch
- 확인용 파일: `backend/output/job_duties/job_duties.csv` (엑셀), `job_duties.json` (직업별로 묶음)
- DB에 저장하려면 `jobs`(job_import)와 `ncs_duties`(base_data)가 먼저 들어 있어야 한다. 없는 건 건너뛰고 경고로 알려 준다
- 직업마다 지우고 다시 넣어서 여러 번 실행해도 결과가 같다

### DB 표 (제안, 팀원이 만들 예정)

```sql
CREATE TABLE job_required_duties (
    job_id       SMALLINT UNSIGNED NOT NULL COMMENT '직업 ID',
    duty_id      INT UNSIGNED NOT NULL COMMENT '직무 ID',
    title_count  SMALLINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '이 직업으로 묶인 NCS 직책 수 (많을수록 대표 직무)',
    sort_order   SMALLINT NOT NULL DEFAULT 0 COMMENT '표시 순서',
    PRIMARY KEY (job_id, duty_id),
    KEY idx_job_required_duties_duty (duty_id),
    CONSTRAINT fk_job_required_duties_job  FOREIGN KEY (job_id)  REFERENCES jobs (id)       ON DELETE CASCADE,
    CONSTRAINT fk_job_required_duties_duty FOREIGN KEY (duty_id) REFERENCES ncs_duties (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='직업에 필요한 직무 (NCS 직책 매핑)';
```

- 표 이름이 바뀌면 `job_required_duty_repository.py`의 `TABLE` 한 줄만 바꾸면 된다
- 배치 분석 결과 표 `job_duties`와 섞지 않는다. 배치는 `job_duties`에 행이 있으면 "분석 끝난 직업"으로 보고 과목 연결·로드맵 만들기를 건너뛰기 때문이다

### 관련 파일

| 단계   | 하는 일                                     | 파일                                                                        |
| ------ | ------------------------------------------- | --------------------------------------------------------------------------- |
| 읽기   | NCS 매핑 파일에서 직업별 직무를 모으고 정렬 | `backend/app/repositories/ncs_files.py` (`load_job_duties`)                 |
| 배치   | 확인용 파일 만들기, `--save`면 DB 저장      | `backend/app/batch/job_duty_list.py`                                        |
| DB     | 저장(`save_all`), 읽기(`list_for_job`)      | `backend/app/repositories/job_required_duty_repository.py`                  |
| API    | `GET /roadmap/duties?job=직업이름`          | `backend/app/server/api/routers/job_duties.py`, `schemas/job_duties.py`     |
| 테스트 | 목록·저장·읽기·파일·API (MySQL 없이 SQLite) | `backend/tests/test_job_duty_list.py`                                       |
