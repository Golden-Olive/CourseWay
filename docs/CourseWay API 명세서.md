# CourseWay API 명세서

- 서버: `http://localhost:8000` (`backend/`에서 `uvicorn app.main:app --reload --port 8000`), 전체 목록과 직접 호출은 `/docs`
- 응답 예시의 값은 모양을 보여 주기 위한 것이다 (실제 값은 DB·분석 결과에 따라 다름)

## 공통 규칙

| 상태 | 뜻                                                                                                                          |
| ---- | --------------------------------------------------------------------------------------------------------------------------- |
| 200  | 정상                                                                                                                        |
| 202  | 직업 분석 중 `{"job", "status", "detail"}` — 뒤에서 분석을 시작했다 (약 45초). 상태 API가 `ready`면 같은 요청을 다시 보낸다 |
| 400  | 잘못된 값 (예: 트랙 세트 규칙 위반)                                                                                         |
| 401  | 로그인 실패, 또는 로그인이 필요한 API에 토큰이 없거나 만료·위조됨 (`WWW-Authenticate: Bearer`)                              |
| 403  | 다른 학생의 학번으로 요청함 (본인 것만 조회 가능)                                                                           |
| 404  | 없는 직업·학생                                                                                                              |
| 422  | 필수 값 빠짐 (FastAPI 기본 검증 오류)                                                                                       |
| 503  | 서버 준비 불가 (DB 접속 정보·OpenAI 키·그래프 파일·`JWT_SECRET`이 없음). 서버는 켜지고 해당 API만 503                      |

- **로그인이 필요한 API**(`GET /students/me`, `POST /students/courses`, `POST /students/token/refresh`, `POST /students/job-analysis`, `POST /roadmap`, `/students/me/roadmaps`)는 `POST /students/login`이 준 토큰을 헤더 `Authorization: Bearer <accessToken>`로 보낸다. 본문의 `studentId`는 토큰의 학번과 같아야 한다
- 그 밖의 API(`/sangsang/*`, `GET /roadmap`, `/fields`, `/search` 등)는 토큰 없이 쓴다. `GET /sangsang/roadmap`은 토큰이 있으면 그 학생의 로드맵으로 기록한다 (틀리거나 만료된 토큰이면 401)

- 분석 상태 `status`: `ready`(끝남) / `processing`(분석 중) / `failed`(실패, 다시 요청하면 다시 시도) / `not_started`
- 직업 분석은 직업마다 한 번만 한다. 미리 해 두면(`python -m app.data_pipeline --warm`) 202 없이 바로 온다

## API 목록

| 화면                    | 요청                                   | 하는 일                                   |
| ----------------------- | -------------------------------------- | ----------------------------------------- |
| 상상로드: 직업으로 시작 | `GET /sangsang/job/sets?job=`          | 직무 + 트랙 세트 추천 (+ 이유)            |
| 상상로드: 트랙으로 시작 | `GET /sangsang/tracks`                 | 고를 수 있는 트랙·학과                    |
| 상상로드: 트랙으로 시작 | `GET /sangsang/track/jobs?set=`        | 직업 추천 (+ 이유)                        |
| 상상로드: 공통          | `GET /sangsang/roadmap?job=&set=`      | 고른 세트의 8학기 로드맵                  |
| 상상로드: 공통          | `GET /sangsang/job/status?job=`        | 직업 분석 상태                            |
| 로드맵 (기본)           | `GET /roadmap?job=`                    | 1위 트랙 세트 로드맵 + 직무 커버율        |
| 로드맵 (로그인)         | `POST /roadmap`                        | 들은 학기는 학생 기록, 남은 학기는 로드맵 |
| 로드맵                  | `GET /roadmap/status?job=`             | 직업 분석 상태                            |
| 로드맵                  | `GET /roadmap/semester?job=&semester=` | 한 학기 과목 + 과목별 관련 직무           |
| 로드맵                  | `GET /roadmap/duties?job=`             | 직업에 필요한 직무                        |
| 직업 선택               | `GET /fields`                          | 직업 분야 + 분야별 직업                   |
| 비교과                  | `GET /extracurricular?job=`            | 직업공통능력 영역 + 영역별 비교과 추천    |
| 학생                    | `POST /students/login`                 | 로그인 (토큰 발급)                        |
| 학생                    | `GET /students/me`                     | 로그인한 학생 정보                        |
| 학생                    | `GET /students/me/roadmaps`            | 내가 연 로드맵 목록                       |
| 학생                    | `POST /students/token/refresh`         | 토큰 재발급                               |
| 학생                    | `GET /students/me/roadmaps/{hash}/courses` | 로드맵에서 고른 과목 조회             |
| 학생                    | `PUT /students/me/roadmaps/{hash}/courses` | 로드맵에서 고른 과목 저장             |
| 학생                    | `POST /students/courses`               | 들은 과목 (학기별)                        |
| 학생                    | `POST /students/job-analysis`          | 직무 분석 (역량·기업)                     |
| 검색                    | `POST /search`                         | 질문 → 답변 + 카드                        |
| 개발용                  | `GET /crag?question=`                  | CRAG 근거 확인                            |
| 개발용                  | `GET /health`                          | 서버 확인 `{"status": "ok"}`              |

## 상상로드 API (`/sangsang`)

직업으로 시작하거나 트랙으로 시작해서 로드맵을 받는다. 로드맵은 요청이 올 때 만들고 저장하며, 같은 요청은 저장한 것을 준다.

| 요청                                                | 정상                              | 그 밖                                          |
| --------------------------------------------------- | --------------------------------- | ---------------------------------------------- |
| `GET /sangsang/job/sets?job=SW 개발자`              | 200 직무 + 세트 전부              | 분석 전 202, 없는 직업 404                     |
| `GET /sangsang/tracks`                              | 200 트랙·학과 목록                |                                                |
| `GET /sangsang/track/jobs?set=V021,V022`            | 200 추천 직업 전부                | 세트 규칙 위반 400                             |
| `GET /sangsang/roadmap?job=SW 개발자&set=V021,V022` | 200 로드맵                        | 분석 전 202, 세트 규칙 위반 400, 없는 직업 404 |
| `GET /sangsang/job/status?job=SW 개발자`            | 200 `{"job", "status", "detail"}` | 없는 직업 404                                  |

- `set`: 트랙 코드를 쉼표로 잇는다. 트랙 2개 또는 학과 1개만 된다 (예: `V021,V022`, 학과는 `Y050`). 순서는 상관없다
- `set` 값은 `/job/sets`의 `sets[].set`, `/tracks`의 `code`를 그대로 쓴다. 로드맵 요청의 `job`은 `/track/jobs`의 `jobs[].job`을 그대로 쓴다
- `score`: 1위 대비 비율 (1위 = 1.0). `reason`: 공백 포함 65~80자
- 로드맵을 처음 만들 때는 빈 학기 채우기(웹 검색 + AI) 때문에 수십 초 걸릴 수 있다. `cached: true`면 저장돼 있던 것이다
- 처음 고른 트랙 세트는 직업 추천 이유를 AI로 쓰느라 몇 초 걸리고, 두 번째부터는 저장한 것을 준다

응답 예시: `GET /sangsang/tracks`

```json
{
  "tracks": [
    { "code": "V021", "name": "모바일소프트웨어트랙", "group": "컴퓨터공학부" }
  ],
  "departments": [
    { "code": "Y050", "name": "미래모빌리티학과", "group": "창의융합대학" },
    { "code": "K191", "name": "IT응용시스템공학과", "group": "미분류" }
  ]
}
```

- `group`: 소속 학부·단과대 (DB `departments.name`, `input/hansung_depts_tracks.csv`의 `group` 열). 모르면 `"미분류"`
- `group`은 이 API에만 있다. 다른 `/sangsang` 응답의 `tracks`는 `code`, `name`만 준다

응답 예시: `GET /sangsang/job/sets?job=SW 개발자`

```json
{
  "job": "SW 개발자",
  "code": "NG0166",
  "duties": [
    { "code": "20010202", "name": "응용SW엔지니어링", "relevance": 100.0 }
  ],
  "sets": [
    {
      "set": "V021,V022",
      "rank": 1,
      "kind": "트랙",
      "tracks": [
        { "code": "V021", "name": "모바일소프트웨어트랙" },
        { "code": "V022", "name": "빅데이터트랙" }
      ],
      "score": 1.0,
      "reason": "65~80자 추천 이유",
      "evidence": [
        {
          "track": "빅데이터트랙",
          "course_code": "V020038",
          "course_name": "기업연계 SW캡스톤디자인",
          "isu_type": "전필",
          "weight": 1.0,
          "duties": ["응용SW엔지니어링"]
        }
      ],
      "missing_courses": ["데이터베이스"],
      "roadmap_saved": false
    }
  ]
}
```

- `kind`: `트랙`(트랙 2개) / `학과`(학과 1개, `tracks`가 1개)
- `missing_courses`: 직업 관련 과목 중 이 세트에 없는 과목. `roadmap_saved`: 누르면 바로 오는지

응답 예시: `GET /sangsang/tracks`

```json
{
  "tracks": [
    { "code": "V021", "name": "모바일소프트웨어트랙" },
    { "code": "V022", "name": "빅데이터트랙" }
  ],
  "departments": [{ "code": "Y050", "name": "미래모빌리티학과" }]
}
```

응답 예시: `GET /sangsang/track/jobs?set=V036,V042`

```json
{
  "set": "V036,V042",
  "tracks": [
    { "code": "V036", "name": "기계시스템디자인트랙" },
    { "code": "V042", "name": "사물인터넷트랙" }
  ],
  "jobs": [
    {
      "rank": 1,
      "job": "기계설계 엔지니어",
      "code": "NG0046",
      "score": 1.0,
      "reason": "65~80자 추천 이유",
      "evidence": []
    }
  ]
}
```

응답 예시: `GET /sangsang/roadmap?job=SW 개발자&set=V021,V022`

```json
{
  "job": "SW 개발자",
  "set": "V021,V022",
  "tracks": [
    { "code": "V021", "name": "모바일소프트웨어트랙" },
    { "code": "V022", "name": "빅데이터트랙" }
  ],
  "total_credits": 124,
  "semesters": [
    {
      "semester": "1-1",
      "credits": 14,
      "courses": [
        {
          "code": "V020038",
          "name": "기업연계 SW캡스톤디자인",
          "credit": 3,
          "reason": "직업 관련",
          "description": "과목 설명",
          "duties": [
            { "code": "20010202", "name": "응용SW엔지니어링", "selected": true, "relevance": 0.59, "ncs_units": ["SW제품 명세 작성"] }
          ]
        }
      ]
    }
  ],
  "cached": false,
  "stored": true,
  "roadmap_hash": "64자 해시",
  "selected_courses": ["V020038"]
}
```

- `semesters`: 1-1 ~ 4-2 8개 (빈 학기는 `courses`가 빈 배열)
- 과목 `reason`: `직업 관련`, `교양필수`, `○○트랙 전필`, `○○트랙 전기`, `선수: 과목이름`, `○○트랙 전선`, `웹 보충`(빈 학기 채우기)
- 과목 `description`: 과목 설명 (`input/courses.json`, 예전 `/roadmap`과 같은 출처, 파일이 없으면 빈 글자)
- 과목 `duties`: 이 과목과 연결된 직무 (이 직업의 직무 `selected: true`가 먼저, 그다음 `relevance` 높은 순). 분석된 직무와 이어진 적 없는 과목(교양·트랙 전선 등)은 빈 배열
- `stored: false`: 만들기만 하고 저장하지 못함 (세트를 DB에 붙이지 못한 경우)
- `roadmap_hash`, `selected_courses`: 로그인한 학생의 기록. 손님이거나 기록하지 못했으면 둘 다 `null`. `selected_courses`가 `null`이면 과목을 고친 적 없음(전체 선택)
- 로드맵은 (직업, 세트)마다 1개만 저장하고 모든 학생이 같이 쓴다. 누가 열었는지와 고른 과목만 학생별로 저장한다 (DB `user_roadmaps`)

## 로드맵 API(예전) (`/roadmap`)

| 요청                                                             | 정상                                  | 그 밖                             |
| ---------------------------------------------------------------- | ------------------------------------- | --------------------------------- |
| `GET /roadmap?job=SW 개발자`                                     | 200 로드맵                            | 분석 전 202, 없는 직업 404        |
| `POST /roadmap` 본문 `{"studentId": "학번", "job": "SW 개발자"}` | 200 로드맵 (들은 학기는 학생 기록)    | 분석 전 202, 없는 학생·직업 404, 토큰 없음 401, 남의 학번 403 |
| `GET /roadmap/status?job=SW 개발자`                              | 200 `{"job", "status", "detail"}`     | 없는 직업 404                     |
| `GET /roadmap/semester?job=SW 개발자&semester=2-2`               | 200 그 학기 과목 + 관련 직무          | 없는 직업 404, 학기 형식 틀림 422 |
| `GET /roadmap/duties?job=SW 개발자`                              | 200 필요한 직무 (분석 전이면 빈 배열) | 없는 직업 404                     |

- 로드맵 = 1위 트랙 세트 로드맵이다. 미리 만들어 두지 않으므로 처음 요청이면 그 자리에서 만들고 저장한다 (처음 한 번은 수십 초)
- 로그인 로드맵: 들은 학기는 학생 기록 그대로(`taken: true`), 남은 학기는 로드맵에서 이미 들은 과목을 뺀다

응답 예시: `GET /roadmap?job=SW 개발자`

```json
{
  "job": "SW 개발자",
  "tracks": ["모바일소프트웨어트랙", "빅데이터트랙"],
  "semesters": [
    {
      "semester": "1-1",
      "credits": 14,
      "taken": false,
      "courses": [
        {
          "id": "V020038",
          "name": "기업연계 SW캡스톤디자인",
          "credit": 3,
          "required": true,
          "relevance": "high",
          "kinds": [{ "track": 0, "type": "전필" }],
          "description": "과목 설명",
          "category": null,
          "in_progress": false
        }
      ]
    }
  ],
  "ncs_coverage": {
    "covered": 2,
    "total": 3,
    "duties": ["응용SW엔지니어링", "SW아키텍처"],
    "missing": ["시스템SW엔지니어링"]
  }
}
```

- `relevance`: 직업과의 관련도 `high` / `mid` / `low` / `none` (화면 강조용)
- `kinds[].track`: 추천 트랙 번호 (0 = 1트랙, 1 = 2트랙, 교양·트랙 밖이면 null)

응답 예시: `GET /roadmap/semester?job=SW 개발자&semester=2-2`

```json
{
  "job": "SW 개발자",
  "semester": "2-2",
  "courses": [
    {
      "id": "V020001",
      "name": "자료구조",
      "credit": 3,
      "required": true,
      "ncs_units": ["자료구조 설계"],
      "duties": [
        {
          "name": "응용SW엔지니어링",
          "selected": true,
          "ncs_unit": "자료구조 설계",
          "relevance": 0.8,
          "source": "graph",
          "status": "verified"
        }
      ]
    }
  ]
}
```

응답 예시: `GET /roadmap/duties?job=SW 개발자`

```json
{
  "job": "SW 개발자",
  "duties": [
    { "code": "20010202", "name": "응용SW엔지니어링", "relevance": 100.0 }
  ]
}
```

## 직업 분야 API (`/fields`)

`GET /fields` → 200

```json
[
  {
    "id": 1,
    "slug": "20",
    "name": "정보통신",
    "description": null,
    "jobs": [{ "code": "NG0166", "name": "SW 개발자" }]
  }
]
```

- `slug`: NCS 대분류 코드 (프론트가 색·아이콘을 고를 때 씀)

## 비교과 API (`/extracurricular`)

| 요청                                                         | 정상                              | 그 밖                     |
| ------------------------------------------------------------ | --------------------------------- | ------------------------- |
| `GET /extracurricular?job=인공지능 개발자` (토큰 없음)       | 200 영역 + 비교과 (손님: 이수 표시 없음) | 없는 직업 404, DB 없음 503 |
| `GET /extracurricular?job=인공지능 개발자` + `Authorization: Bearer <토큰>` | 200 + 그 학생의 이수 완료·취득 점수 | 토큰이 틀리거나 만료 401, 토큰의 학번이 DB에 없음 404 |

- 직업에 필요한 직업공통능력 영역을 점수 높은 순으로 최대 3개, 영역마다 비교과를 최대 15개 (추천 점수 → 포인트 순)
- 마감 처리된 프로그램(`programs.status_filter`가 `closed/end`)은 추천 후보에서 빠진다. 이수 내역(`donePrograms`)에는 마감된 프로그램도 나온다
- 프로그램 `title`에는 학기가 `[2026-2학기] 제목`처럼 앞에 붙어 있다 (`input/hsportal_programs.csv`의 제목 그대로)
- 미리 저장(`python -m app.competency.build`)을 안 했으면 처음 요청 때 AI로 계산하고 저장한다 (처음 한 번만 몇 초~수십 초)
- 날짜는 한국 시간 `YYYY-MM-DDTHH:mm`, `type`은 프로그램 유형 (학습역량강화 등)
- 로그인은 선택: 토큰이 있으면 그 학생, 없으면 손님. 학번은 주소로 받지 않는다 (프론트 `apiGet`이 토큰을 자동으로 붙임)
- `total`: 이수 완료 프로그램 포인트 합 (DB `user_programs`, 손님이면 0), `goal`: 졸업 기준 800
- `doneCount`: 이수 완료한 비교과 수. 추천 목록에 없는 것도 세서 `total`과 맞음 (손님이면 0). 목록 안의 `done`은 그중 화면에 나온 것 표시
- `donePrograms`: 이수 완료한 비교과 목록 `[{id, title, point, end, type, summary, runStart, runEnd, term, studentTerm}]` (학생 기록 순서). `id`는 비교과 목록(`programs`)에 연결되지 않은 이수 내역이면 `null`, `point`는 학생이 받은 포인트, `end`는 참여 종료일(`YYYY-MM-DD`). 손님이면 빈 배열
  - `term`(달력 학기, 예 `"2026-2"`)은 프로그램 제목 맨 앞의 `[YYYY-N학기]`에서 읽고, 접두가 없으면 `null`. `studentTerm`(`{year, semester, label}`, 예 `{"year": 2, "semester": 2, "label": "2학년 2학기"}`)은 그 학기가 이 학생의 몇 학년 몇 학기인지: `(접두 연도 − 입학연도) × 2 + N`번째 학기이고, 입학연도는 DB `users.admission_year`(없으면 학번 앞 두 자리). 입학 전이거나 4학년 2학기 이후, 손님이거나 `term`이 `null`이면 `null`. 휴학은 고려하지 않음. 추천 목록의 `programs[]`에도 같은 `term`, `studentTerm`이 있다
  - `type`(유형), `summary`(요약, 비어 있으면 상세 내용 앞부분), `runStart`·`runEnd`(운영 기간, 한국 시간 `YYYY-MM-DDTHH:mm`)는 비교과 목록에 연결된 이수 내역에만 있고, 연결되지 않은 이수 내역은 모두 `null`

응답 예시: `GET /extracurricular?job=인공지능 개발자` (로그인 토큰 있음)

```json
{
  "job": "인공지능 개발자",
  "total": 40,
  "goal": 800,
  "doneCount": 2,
  "donePrograms": [
    { "id": 900009, "title": "[2025-1학기] 신입생 진로탐색 특강", "point": 20, "end": "2025-06-21",
      "type": "진로·취업지원", "summary": "신입생을 위한 진로 탐색 특강", "runStart": "2025-03-02T09:00", "runEnd": "2025-06-21T18:00",
      "term": "2025-1", "studentTerm": { "year": 1, "semester": 1, "label": "1학년 1학기" } },
    { "id": 900014, "title": "[2025-2학기] IT 직무 멘토 특강", "point": 20, "end": "2025-12-21",
      "type": "전공역량강화", "summary": "현직 IT 직무 멘토가 들려주는 직무 이야기", "runStart": "2025-09-01T09:00", "runEnd": "2025-12-21T18:00",
      "term": "2025-2", "studentTerm": { "year": 1, "semester": 2, "label": "1학년 2학기" } }
  ],
  "abilities": [
    {
      "id": "0007",
      "name": "디지털능력",
      "score": 0.95,
      "competency": "디지털활용능력",
      "reason": "이 능력이 필요한 이유",
      "programs": [
        {"id": 14019, "title": "[2026-2학기] D-School", "point": 30, "done": false, "type": "학습역량강화", "summary": "요약",
         "applyEnd": "2026-12-31T09:00", "runStart": "2026-08-31T09:00", "runEnd": "2026-12-31T09:00",
         "url": "https://hsportal.hansung.ac.kr/ko/program/all/view/14019", "score": 0.855,
         "term": "2026-2", "studentTerm": { "year": 2, "semester": 2, "label": "2학년 2학기" }}
      ]
    }
  ]
}
```

- `abilities[].id`: 직업공통능력 영역 코드. `competency`·`reason`: 영역 점수를 정한 하위능력과 그 이유
- `programs[].score`: 이 직업 기준 추천 점수 (직업의 하위능력 점수 × 프로그램의 그 하위능력 점수)

## 학생 API (`/students`)

| 요청                                                    | 인증 | 정상                   | 그 밖                                         |
| ------------------------------------------------------- | ---- | ---------------------- | --------------------------------------------- |
| `POST /students/login` 본문 `{"studentId", "password"}` | 없음 | 200 토큰 + 학생 정보   | 아이디·비밀번호 틀림 401                      |
| `GET /students/me`                                      | 토큰 | 200 학생 정보          | 토큰 없음·만료 401                            |
| `POST /students/courses` 본문 `{"studentId"}`           | 토큰 | 200 들은 과목 (학기순) | 토큰 없음 401, 남의 학번 403, 없는 학생 404   |
| `POST /students/job-analysis` 본문 `{"studentId"}`      | 토큰 | 200 역량·기업 분석     | 토큰 없음 401, 남의 학번 403, 데이터 없음 404 |
| `GET /students/me/roadmaps`                             | 토큰 | 200 내 로드맵 (최근순) | 토큰 없음·만료 401                            |
| `POST /students/token/refresh`                          | 토큰 | 200 새 토큰            | 토큰 없음·만료, 지워진 계정 401               |
| `GET /students/me/roadmaps/{hash}/courses`              | 토큰 | 200 고른 과목          | 토큰 없음 401, 내 기록에 없는 해시 404, 형식 오류 422 |
| `PUT /students/me/roadmaps/{hash}/courses` 본문 `{"courses"}` | 토큰 | 204 (본문 없음) | 토큰 없음 401, 내 기록에 없는 해시 404, 형식 오류 422 |

- 학번은 주소에 넣지 않고 본문으로 보낸다 (문자열만, 숫자·빈 문자열은 422)
- 데이터: DB `users`, `user_*` 표 (`python -m app.user_import`로 `input/students_fake.json`, `input/job_analysis_fake.json`을 적재)
- 가상 학생의 초기 비밀번호는 `test1234` (DB에는 해시로만 저장)
- 아이디가 없는 경우와 비밀번호가 틀린 경우는 같은 401 메시지로 응답한다
- 토큰은 JWT(HS256), 기본 1440분(하루) 유효 (`JWT_EXPIRE_MINUTES`). 만료되면 다시 로그인한다 (별도 갱신 토큰 없음)
- 만료 전에 `POST /students/token/refresh`를 부르면 `{"accessToken", "tokenType", "expiresIn"}`으로 새 토큰을 준다. 이전 토큰도 자기 만료 시각까지는 유효하다
- 프론트는 화면을 조작하는 동안 30분마다 재발급받고, `expiresIn`만큼 조작이 없으면 로그아웃시킨다. 창을 닫아도 로그아웃된다 (`sessionStorage`)
- 토큰에는 학번만 들어 있다 (`sub`). 프론트는 로그인 응답을 `sessionStorage`에 저장하고, 401을 받으면 로그아웃시킨다

응답 예시: `GET /students/me/roadmaps`

```json
[
  {
    "hash": "64자 해시",
    "job": "SW 개발자",
    "set": "V021,V022",
    "selectedCourses": null,
    "createdAt": "2026-12-28T03:00:00Z",
    "lastOpenedAt": "2026-12-28T05:00:00Z"
  }
]
```

- 로그인하고 `GET /sangsang/roadmap`을 받으면 자동으로 기록된다. 같은 직업·세트를 다시 열면 `lastOpenedAt`만 바뀐다
- `hash`: 직업 코드 + 정렬한 트랙 코드의 SHA-256. 학생이 달라도 같은 로드맵이면 같은 값이다
- `GET …/courses`는 고른 과목을 이름·학점과 함께 저장한 순서로 준다. `courses`가 `null`이면 고친 적 없음(전체 선택). 과목 표에 없는 학수번호는 `name`, `credits`가 `null`이다

  ```json
  { "hash": "64자 해시", "job": "SW 개발자", "set": "V021,V022",
    "courses": [{ "code": "V020038", "name": "기업연계 SW캡스톤디자인", "credits": 3 }] }
  ```

- `PUT …/courses`의 `courses`: 고른 과목의 학수번호 배열(최대 200개). `null`이면 전체 선택으로 되돌리고, 빈 배열이면 전부 해제한 것이다

응답 예시: `POST /students/login` (`GET /students/me`는 `accessToken`, `tokenType`, `expiresIn`을 뺀 같은 모양)

```json
{
  "studentId": "2471256",
  "name": "홍길동",
  "department": "IT공과대학",
  "grade": 3,
  "semester": 1,
  "finishedAll": false,
  "tracks": { "first": "모바일소프트웨어트랙", "second": "빅데이터트랙" },
  "accessToken": "eyJhbGciOiJIUzI1NiIs...",
  "tokenType": "bearer",
  "expiresIn": 7200
}
```

응답 예시: `POST /students/courses`

```json
{
  "studentId": "2471256",
  "name": "홍길동",
  "semesters": [
    {
      "semester": "1-1",
      "courses": [
        {
          "code": "V020001",
          "name": "자료구조",
          "credits": 3,
          "category": "전공필수",
          "inProgress": false
        }
      ]
    }
  ]
}
```

응답 예시: `POST /students/job-analysis` (주요 칸)

```json
{
  "studentId": "2471256",
  "profile": {
    "name": "홍길동",
    "status": "2학년 2학기까지 이수",
    "majors": ["모바일소프트웨어트랙"],
    "summary": "요약"
  },
  "competencies": [
    {
      "id": "c1",
      "ncsCode": "20010202",
      "name": "응용SW엔지니어링",
      "level": 60,
      "grid": [0, 1],
      "evidenceCourses": ["V020001"]
    }
  ],
  "commonCompetencies": [
    { "id": "k1", "name": "문제해결능력", "level": 70, "evidence": "" }
  ],
  "ownedCertificates": [],
  "companies": [
    {
      "id": "co1",
      "name": "회사",
      "role": "추천 직무",
      "industry": "IT",
      "website": "https://…",
      "description": "설명",
      "pick": true,
      "certificates": [],
      "advice": "조언",
      "requirements": [{ "id": "c1", "required": 80 }],
      "recommendedCourses": [
        {
          "code": "V020038",
          "name": "기업연계 SW캡스톤디자인",
          "semester": "4-1"
        }
      ],
      "nextSteps": []
    }
  ]
}
```

## 검색 API (`/search`)

`POST /search` 본문 `{"question": "웹 개발자 2학년 때 뭐 들어?", "context": null}` → 200 (DB·OpenAI 키가 없으면 503)

```json
{
  "answer": "답변 문장",
  "text": [
    { "t": "답변 ", "em": false },
    { "t": "강조", "em": true }
  ],
  "highlights": ["강조"],
  "cards": [{ "type": "semester_courses", "data": {} }],
  "follow_ups": ["3학년은요?"],
  "sources": [{ "kind": "db", "title": "웹 개발자 기본 로드맵", "url": "" }],
  "route": "db",
  "context": {
    "intent": "semester_courses",
    "job": "웹 개발자",
    "year": 2,
    "term": null,
    "track": null,
    "course": null,
    "duty": null
  },
  "timings": { "total": 1200 },
  "inherited": {}
}
```

- 이어 묻기: 응답의 `context`를 다음 요청에 그대로 넣는다 (예: "3학년은요?")
- `cards[].type`: `semester_courses`, `roadmap`, `roadmap_building`, `track_courses`, `course_info`, `job_list`, `job_info`, `duty_info`, `program_list`, `choice`
- `route`: `db`, `graph`, `graph_web`, `web`, `llm`(AI 일반 지식), `none`
- 직업 로드맵 질문(학년 질문 포함)인데 저장된 1위 세트 로드맵이 없으면 "만드는 중" 답 + `roadmap_building` 카드 `{ job: { code, name }, tracks }` (tracks는 1위 세트 트랙 이름, 분석 전이면 빈 배열)
  - 화면이 카드를 받으면 `GET /sangsang/job/sets` → `GET /sangsang/roadmap`(1위 세트)로 실제로 만들어 저장하고, 다 되면 같은 질문을 다시 보낸다 (그때는 `roadmap`/`semester_courses` 카드)
- 비교과 질문(`intent`: `extracurricular`)은 `program_list` 카드 `{ title, job?, groups: [{ label, programs: [{ id, title, type, point, url, applyEnd, score }] }] }`
  - 직업이 있으면 `GET /extracurricular`와 같은 계산 (직업공통능력 영역별 묶음, `label`은 "영역 · 하위능력"), 이수 내역은 반영하지 않음 (검색은 토큰을 받지 않음)
  - 마감 처리된 프로그램(`closed/end`)은 어느 경우에도 나오지 않는다
  - 직업이 없거나 직업 목록에 없는 이름이면 묶음 하나 (`label` 빈 문자열): "신청·모집·마감"이면 신청 가능한 것 마감순, "포인트"면 포인트순, 그 밖에는 신청 가능한 것 포인트순
  - `applyEnd`는 한국 시간 `MM/DD`

## 개발용

- `GET /crag?question=백엔드 개발자` → `{"question", "action": "CORRECT|AMBIGUOUS|INCORRECT", "web_query", "documents": [{"source", "content", "url", "score"}], "answer"}` (OpenAI 키 필요)
- `GET /health` → `{"status": "ok"}`
