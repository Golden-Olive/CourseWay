# tests

backend 폴더에서 실행

## 파일

| 파일                        | 하는 일                                                                   |
| --------------------------- | ------------------------------------------------------------------------- |
| run_one_job.py              | 직업 1개를 실제 배치 코드로 분석하고 결과만 출력 (DB에 저장 안 함)        |
| graph_roadmap_repository.py | run_one_job.py가 쓰는 메모리 저장소 (DB 대신 그래프에서 직업·과목을 읽음) |
| search_eval/cases.py        | 검색 채점용 질문 모음 (정답은 input/courses.json에서 규칙으로 뽑음)       |
| search_eval/run_eval.py     | 검색 채점 (실제 DB·LLM, 분류별 정답률, 저장·비교)                         |
| search_eval/check_offline.py | 검색 규칙 오프라인 점검 (DB·OpenAI 없이 몇 초)                           |

## 테스트 방법

### 1. 직업 1개 확인 (DB 안 씀)

```bash
python -m tests.run_one_job --job "UI/UX 개발자"             # LLM 사용 (OpenAI 비용 있음)
python -m tests.run_one_job --job "UI/UX 개발자" --dry-run   # LLM 없이 직무·그래프 근거만 확인 (무료)
python -m tests.run_one_job --job "UI/UX 개발자" --out result.json   # 결과를 JSON 파일로 저장
```

### 2. 실제 배치 (DB에 저장)

```bash
python -m app.job_import --no-llm                    # 직업 목록(jobs) 넣기, 처음 1번
python -m app.batch.build_links --job "UI/UX 개발자"  # 기본 데이터 적재 → 분석 → 저장
```

- 저장 직전에 결과가 가리키는 직무·과목·트랙만 DB에 넣음 (app/batch/base_data.py의 BaseDataWriter)

## 필요한 것

- backend/.env: DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME, OPENAI_API_KEY
- output/export 그래프 (없으면 output/export/sample 시험용 그래프를 씀)

### 3. 검색 점검 (자연어 검색)

```bash
python -m tests.search_eval.check_offline                         # 규칙만 점검 (DB·OpenAI 없이, 무료)
python -m app.search.index_build                                  # 검색 색인 만들기 (별칭 + 임베딩, 처음 1번, 약 1센트 미만)
python -m tests.search_eval.run_eval --save baseline              # 실제 DB·LLM으로 채점하고 결과 저장
python -m tests.search_eval.run_eval --compare baseline           # 고친 뒤 다시 채점해서 저장해 둔 결과와 비교
python -m tests.search_eval.run_eval --cat 이어묻기 --show-pass    # 분류 하나만, 통과한 것도 출력
```

- 색인을 안 만들면 글자 비교만 쓰고(줄임말·뜻 검색 꺼짐), 서버 로그에 안내가 나옴
- 색인은 서버를 다시 켜야 반영됨
