# CourseWay
지식그래프와 LLM으로 교과목 로드맵을 추천하고 NCS 직무역량과 연결해주는 진로 로드맵 서비스

## 프론트엔드 실행 방법
Node.js 18 이상이 필요하다.

```
cd frontend
npm install
npm start
```

브라우저에서 http://localhost:5173 을 연다.

## 테스트 계정
로그인은 백엔드(FastAPI, http://localhost:8000)가 켜져 있어야 한다. 프론트가 `POST /students/login`으로 학번과 비밀번호를 보내면 백엔드가 `backend/input/students_fake.json`의 가상 학생과 비교한다.

비밀번호는 모두 `test1234`이다. (`students_fake.json`에는 비밀번호가 없고, `backend/app/helpers/config.py`의 `DEMO_STUDENT_PASSWORD` 하나를 같이 쓴다.)

| 학번 | 이름 | 소속 | 상태 |
| --- | --- | --- | --- |
| 2671042 | 김서연 | AI응용학과 | 1학년 1학기 수강 중 |
| 2571318 | 박준호 | 빅데이터트랙 · 시스템반도체트랙 | 2학년 2학기까지 이수 (지금 3학년 1학기) |
| 2471256 | 정민서 | 전자트랙 · 기계시스템디자인트랙 | 3학년 2학기까지 이수 (지금 4학년 1학기) |
| 2371097 | 최지우 | 웹공학트랙 · 모바일소프트웨어트랙 | 4학년 2학기까지 이수 (졸업예정) |

로그인과 로드맵 저장은 데모용이다. 선택한 직업과 과목은 브라우저(`localStorage`)에 저장된다.

## 선택한 직업·과목 초기화
브라우저 개발자도구(F12) 콘솔에서 실행한다. 학번은 로그인한 계정으로 바꾼다.

```
localStorage.removeItem('courseway.plan.2671042'); location.reload()
```
