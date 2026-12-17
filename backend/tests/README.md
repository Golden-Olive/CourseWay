# tests

backend 폴더에서 실행

## 파일

| 파일                        | 하는 일                                                                                                |
| --------------------------- | ------------------------------------------------------------------------------------------------------ |
| seed_base_data.py           | [임시] input·그래프 파일을 읽어서 DB 기본 데이터(jobs, ncs_duties, courses, curriculum_courses)를 넣음 |
| run_one_job.py              | 직업 1개를 실제 배치 코드로 분석하고 결과만 출력 (DB에 저장 안 함)                                     |
| graph_roadmap_repository.py | run_one_job.py가 쓰는 메모리 저장소 (DB 대신 그래프에서 직업·과목을 읽음)                              |

## 테스트 방법

### 1. DB 기본 데이터 넣기 (DB가 비어 있을 때 1번)

```bash
python -m tests.seed_base_data
```

- 과목 학기 = 그래프의 학년(target_year) + 개설 학기 (예: 3학년 1학기 → 3-1)
- 학년이 없는 과목(대부분 교양)은 교육과정에 안 들어감
- 여러 번 실행해도 됨

### 2. 직업 1개 확인 (DB 안 씀)

```bash
python -m tests.run_one_job --job "인공지능 개발자"             # LLM 사용 (OpenAI 비용 있음)
python -m tests.run_one_job --job "인공지능 개발자" --dry-run   # LLM 없이 직무·그래프 근거만 확인 (무료)
python -m tests.run_one_job --job "인공지능 개발자" --out result.json   # 결과를 JSON 파일로 저장
```

### 3. 실제 배치 (DB에 저장)

```bash
python -m app.batch.build_links --job "인공지능 개발자"
```

## 필요한 것

- backend/.env: DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME, OPENAI_API_KEY
- output/export 그래프 (없으면 output/export/sample 시험용 그래프를 씀)
