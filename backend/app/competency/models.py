"""직업공통능력·비교과 추천에 쓰는 값

- Competency      : 직업공통능력 하위능력 (21개, ncs_competencies) + 속한 영역 (7개, ncs_competency_areas)
- Program         : 비교과 프로그램 (programs, 시간은 DB 그대로 UTC)
- CompetencyScore : 능력 하나의 점수(0~1) + 이유 (직업 → 능력, 프로그램 → 능력 둘 다)
- AbilityPick     : 화면 한 칸 = 영역 하나 + 그 영역에서 고른 프로그램들
"""
from dataclasses import dataclass, field
from datetime import date, datetime


@dataclass(frozen=True)
class Competency:
    code: str              # 하위능력코드 (000101)
    name: str              # 하위능력명 (문서소통능력)
    area_code: str         # 영역코드 (0001)
    area_name: str         # 영역명 (의사소통능력) → 화면 칸 제목
    description: str = ""


@dataclass(frozen=True)
class Program:
    id: int
    title: str
    category: str          # 학습역량강화 등 → 화면의 type
    point: int
    url: str
    summary: str = ""
    apply_start: datetime | None = None   # UTC (한국 시간 -9시간)
    apply_end: datetime | None = None
    run_start: datetime | None = None
    run_end: datetime | None = None


@dataclass(frozen=True)
class CompetencyScore:
    code: str              # 하위능력코드
    score: float           # 0~1
    reason: str = ""


@dataclass
class AbilityPick:
    area_code: str
    area_name: str
    score: float                           # 이 직업에서 영역 점수 (영역 안 하위능력 점수 중 최고)
    reason: str = ""                       # 그 최고 하위능력의 이유
    competency: str = ""                   # 그 최고 하위능력 이름
    programs: list[tuple[Program, float]] = field(default_factory=list)   # (프로그램, 이 직업 기준 점수)


@dataclass(frozen=True)
class DoneProgram:
    id: int | None                         # 비교과 프로그램 번호 (programs에 이름이 같은 게 없으면 None)
    title: str                             # 프로그램 이름 (학생 기록 원문)
    point: int                             # 받은 포인트
    end: date | None = None                # 참여 종료일
    type: str | None = None                # 프로그램 유형 (programs.category, 연결 안 된 이수 내역이면 None)
    summary: str | None = None             # 프로그램 요약 (없으면 상세 내용 앞부분)
    run_start: datetime | None = None      # 운영 시작 (UTC, programs.run_start)
    run_end: datetime | None = None        # 운영 종료 (UTC, programs.run_end)


@dataclass(frozen=True)
class StudentPrograms:
    done_ids: frozenset[int]               # 이수한 프로그램 번호 (user_programs.program_id, 이름이 같아 연결된 것)
    done_titles: frozenset[str]            # 이수한 프로그램 이름 (비교용으로 공백 빼고 소문자, 번호가 없을 때 대신 씀)
    done_count: int                        # 이수한 프로그램 수 (추천 목록에 없는 것도 포함)
    total: int                             # 이수한 프로그램 포인트 합
    goal: int                              # 졸업 기준 비교과 포인트
    done: tuple[DoneProgram, ...] = ()     # 이수한 프로그램 목록 (학생 기록 순서)
    admission_year: int | None = None      # 입학연도 (users.admission_year, 없으면 학번 앞 두 자리). 학생 기준 학기 계산용
