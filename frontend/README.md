# CourseWay Frontend

## 실행 방법
Node.js 18 이상이 필요해요.

```
cd frontend
npm install
npm start
```

브라우저에서 http://localhost:5173 을 열면 돼요.

폰트(Pretendard, Sora)는 `npm install` 때 같이 설치되거나 프로젝트에 들어 있어서, 컴퓨터에 따로 설치하지 않아도 같은 모양으로 보여요.

## 테스트 계정 (비밀번호는 모두 `test1234`)
백엔드 DB에 `python -m app.user_import`로 적재한 가상 학생이에요.

| 학번 | 이름 | 비고 |
| --- | --- | --- |
| 2671042 | 김서연 | 1학년 1학기 수강 중, AI응용학과 |
| 2571318 | 박준호 | 2학년 2학기까지 이수, 빅데이터트랙 + 시스템반도체트랙 |
| 2471256 | 정민서 | 3학년 2학기까지 이수, 전자트랙 + 기계시스템디자인트랙 |
| 2371097 | 최지우 | 4학년 2학기까지 이수, 웹공학트랙 + 모바일소프트웨어트랙 |

직무분석은 백엔드 서버(http://localhost:8000)가 켜져 있으면 로그인한 학생의 데이터를 보여줘요. 서버가 꺼져 있거나 데이터가 없는 학번이면 예시 데이터가 보여요.

로드맵 선택은 브라우저(`localStorage`)에 저장돼요.

## 로그인과 토큰
- 로그인하면 서버가 준 학생 정보와 접근 토큰(`accessToken`)을 `sessionStorage`(`courseway.user`)에 저장해요. 탭을 닫으면 지워져요.
- `src/shared/api/client.js`(`apiGet`, `apiPost`)와 직무분석 API는 토큰이 있으면 `Authorization: Bearer <토큰>` 헤더를 자동으로 붙여요. 저장·헤더·만료 처리는 `src/shared/api/session.js`에 모여 있어요.
- 토큰이 만료되거나 잘못돼서 서버가 401을 주면 로그인 정보를 지우고 로그인 창을 다시 띄워요 (`AUTH_EXPIRED_EVENT`, `App.jsx`).
- 새로 `fetch`를 직접 쓰는 API 파일을 만들면 `withAuth()`로 헤더를 붙이고, 401이면 `expireSession(token)`을 불러 주세요. 공통 함수(`apiGet`, `apiPost`)를 쓰면 따로 할 일이 없어요.
- 토큰 유효 시간은 기본 120분이에요. 만료되면 다시 로그인하면 돼요.
