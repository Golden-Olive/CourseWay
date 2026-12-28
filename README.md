# CourseWay
지식그래프와 LLM으로 교과목 로드맵을 추천하고 NCS 직무역량과 연결해주는 진로 로드맵 서비스

## 접속 방법
`http://<서버IP>`

비밀번호는 모두 `test1234`이다.

| 학번 | 이름 | 상태 |
| --- | --- | --- |
| 2671042 | 김서연 | 1학년 1학기 수강 중 |
| 2571318 | 박준호 | 3학년 1학기 |
| 2471256 | 정민서 | 4학년 1학기 |
| 2371097 | 최지우 | 졸업예정 |

## 서버 설정 (Ubuntu)
가상환경, `.env`, DB 적재는 [backend/README.md](backend/README.md)를 따른다. 아래는 서버에서 다르게 한 부분이다.

### 백엔드 (`backend` 폴더)
```
uvicorn app.main:app --port 8000
```

### 프론트 (`frontend` 폴더)
```
npm install
npm r un build
npm run preview -- --host 0.0.0.0 --port 5173
```
`/api` 요청은 프론트가 서버 안의 8000으로 넘기므로 8000은 외부에 열지 않는다.

### 80번 포트 연결
```
sudo iptables -t nat -A PREROUTING -p tcp --dport 80 -j REDIRECT --to-port 5173
```
