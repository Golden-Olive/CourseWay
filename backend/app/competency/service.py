"""비교과 추천 서비스 (Facade): 라우터·사전 저장 CLI가 이것 하나만 부름

저장돼 있으면 읽고, 없으면 그때 계산해서 저장 (Cache-Aside, 상상로드 직업 분석과 같은 방식)
- ensure_programs : 아직 매칭 안 된 비교과만 AI로 매칭 → program_ncs_competencies
                    (사전 저장을 안 했으면 첫 요청 때 전체를 한 번 매칭, 그다음부터는 새 프로그램만)
- ensure_job      : 그 직업의 능력 점수가 없으면 그 직업만 AI로 계산 → job_ncs_competencies
- recommend       : 위 둘을 확인한 뒤 AI 없이 영역 3개 + 영역별 프로그램 15개를 고름
- 같은 직업·프로그램을 동시에 두 번 계산하지 않게 잠금 (Single-flight)
"""
import logging
import threading
from dataclasses import dataclass, field

from app.domain.models import Job

from .matching import JobCompetencyScorer, ProgramMatcher
from .models import AbilityPick, CompetencyScore, DoneProgram, StudentPrograms
from .recommender import pick_programs
from .repository import DBCompetencyRepository
from .students import DEFAULT_GOAL, DbStudentPrograms, normalize_title

logger = logging.getLogger(__name__)


@dataclass
class Extracurricular:
    job: str
    total: int
    goal: int
    done_count: int
    abilities: list[AbilityPick]
    done_programs: list[DoneProgram] = field(default_factory=list)   # 이수한 프로그램 목록 (손님이면 빈 목록)
    done_ids: set[int] = field(default_factory=set)
    admission_year: int | None = None      # 로그인 학생의 입학연도 (손님이면 None)


class StudentNotFound(KeyError):
    pass


class ExtracurricularService:
    def __init__(self, repo: DBCompetencyRepository, matcher: ProgramMatcher, scorer: JobCompetencyScorer,
                 students: DbStudentPrograms | None = None):
        self._repo = repo
        self._matcher = matcher
        self._scorer = scorer
        self._students = students
        self._program_lock = threading.Lock()
        self._job_locks: dict[str, threading.Lock] = {}
        self._locks_lock = threading.Lock()

    # ---------------- 사전 저장 / 필요할 때 계산 ----------------
    def ensure_programs(self) -> int:
        """매칭 안 된 프로그램만 매칭해서 저장. 새로 매칭한 수"""
        with self._program_lock:
            done = self._repo.matched_program_ids()
            todo = [p for p in self._repo.list_programs() if p.id not in done]
            if not todo:
                return 0
            logger.info("[비교과 매칭] 아직 안 한 프로그램 %d개", len(todo))
            scores = self._matcher.match(todo, self._repo.list_competencies())
            self._repo.save_program_scores(scores)
            return len(scores)

    def ensure_job(self, job: Job, redo: bool = False) -> list[CompetencyScore]:
        """직업의 하위능력 점수 (없으면 계산해서 저장, AI가 실패하면 빈 목록)"""
        with self._job_lock(job.id):
            if not redo:
                saved = self._repo.job_scores(job.id)
                if saved:
                    return saved
            scores = self._scorer.score(job.id, job.name, self._repo.list_competencies())
            self._repo.save_job_scores(job.id, scores)
            return scores

    def _job_lock(self, job_id: str) -> threading.Lock:
        with self._locks_lock:
            return self._job_locks.setdefault(job_id, threading.Lock())

    # ---------------- 추천 ----------------
    def list_programs(self) -> list:
        """비교과 전체 (검색의 신청 가능·포인트순 목록용, AI 없음)"""
        return self._repo.list_programs()

    def recommend(self, job: Job, student_id: str | None = None) -> Extracurricular:
        student = self._student(student_id)
        self.ensure_programs()
        job_scores = self.ensure_job(job)
        programs = self._repo.list_programs()
        abilities = pick_programs(job_scores, self._repo.list_competencies(), self._repo.program_scores(), programs)
        done_ids = set()
        if student is not None:
            done_ids = {p.id for p in programs if p.id in student.done_ids or normalize_title(p.title) in student.done_titles}
        return Extracurricular(job=job.name, total=student.total if student else 0,
                               goal=student.goal if student else DEFAULT_GOAL,
                               done_count=student.done_count if student else 0,
                               abilities=abilities, done_ids=done_ids,
                               done_programs=list(student.done) if student else [],
                               admission_year=student.admission_year if student else None)

    def _student(self, student_id: str | None) -> StudentPrograms | None:
        if not student_id:
            return None
        found = self._students.get(student_id) if self._students else None
        if found is None:
            raise StudentNotFound(student_id)
        return found
