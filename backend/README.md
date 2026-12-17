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
