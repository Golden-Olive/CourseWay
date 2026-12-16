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

