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

### 실행
`backend/` 폴더에서 실행한다.

```
python -m app.graph.run_all     # 뼈대 만들기부터 export까지 전부
python -m app.graph.run         # 뼈대(nodes, edges)는 이미 있다고 보고 embed부터
```

옵션 (두 명령 공통)

| 옵션 | 설명 |
| --- | --- |
| `--test` | 시험 모드. 시험 과목만 처리하고 결과를 `export/sample/`에 저장 |
| `--from 단계명` | 이 단계부터 끝까지 실행 |
| `--only 단계명` | 이 단계 하나만 실행 |
| `--yes` | judge 전 비용 확인 질문 생략 |

단계 순서: `build_ncs` → `build_courses` → `make_chunks` → `embed` → `retrieve` → `judge` → `aggregate` → `export`
(`run`은 `embed`부터)

- `judge`는 OpenAI 호출 비용이 든다. 처음에는 `--test`로 돌리거나 `python -m app.graph.judge --dry-run`으로 호출 수와 토큰 규모를 먼저 확인한다. 옵션 없이 실행하면 judge 직전에 같은 규모를 보여 주고 계속할지 묻는다.
- `embed`와 `judge`는 중간에 끊겨도 같은 명령으로 다시 실행하면 이어서 한다. 나머지 단계는 다시 만들어 덮어쓴다.
- 단계가 실패하면 원인을 고친 뒤 `--from 실패한단계`로 다시 실행한다.

### 결과 (`backend/output/`)
- `nodes/`, `edges/`: 노드와 엣지 (jsonl)
- `export/`: `nodes.jsonl`, `edges.jsonl`, `manifest.json` (`--test`는 `export/sample/`)
- `reports/`: 단계별 리포트
- `work/`: 임베딩과 judge 캐시 등 중간 산출물
- `viz/`: 개발용 그래프 뷰어가 읽는 `graph.json` (아래 `viz_export`로 생성)

## 지식 그래프 뷰어 (`tools/graph_viewer`, 개발용)

그래프 품질을 눈으로 확인하는 개발용 페이지다. 학생용 `frontend`(5173), FastAPI(8000)와 따로 돌아간다.

### 실행
`backend/` 폴더에서 실행한다.

```
python -m app.graph.viz_export     # output/ 결과로 output/viz/graph.json 만들기
python -m http.server 8100         # 정적 파일 서버 켜기
```

- 브라우저에서 `http://localhost:8100/tools/graph_viewer/`로 접속한다
- 서버는 이 터미널이 켜져 있는 동안만 돌아간다. 다 보면 `Ctrl+C`로 끈다
- HTML 파일을 더블클릭(`file://`)으로 열면 `graph.json`을 읽지 못한다. 반드시 서버로 연다
- 인덱싱 결과가 바뀌면 `viz_export`만 다시 실행하고 브라우저를 새로 고친다
- `viz_export`는 입력 파일을 읽기만 한다. 인덱싱 중에도 실행할 수 있다
- `edges/course_element.jsonl`, `edges/course_unit.jsonl`이 아직 없으면 `work/judge_cache.jsonl`의 2점 이상으로 임시 통합 엣지를 만든다. 어느 쪽을 썼는지는 오른쪽 패널의 범례 아래에 표시된다

### 화면
| 페이지 | 설명 |
| --- | --- |
| `index.html` | 개요. 왼쪽부터 트랙, 과목 / 통합 영역 / 능력단위, 세분류, 직업 순으로 고정 배치. 능력단위를 클릭하면 요소가 펼쳐지고, 다시 클릭하면 접힌다 |
| `ego.html` | 상세. 과목·직업·능력단위 하나를 중심으로 과목→요소 판정(점수·근거)까지 그린다. 개요의 상세 패널에서 "상세 그래프 열기"로 들어간다 |

- 색: 한성대(트랙·과목)는 주황 계열, NCS(능력단위·세분류·직업·요소)는 파랑 계열, 통합 엣지는 마젠타
- 과목-요소 엣지: 3점 실선, 2점 점선, 탈락(0~1점) 회색 점선(체크해야 보임)
