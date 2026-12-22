"""실제 그래프로 만드는 임시 저장소 (DB 연결 전에 실제 데이터로 돌려보기용)

- 직업·직무·과목을 팀원 그래프 결과(output/export)에서 읽음
- 분석 결과(직업 → 직무, 직무 → 과목)는 메모리에만 저장 (DB에는 안 씀)
- RoadmapRepository 인터페이스를 그대로 구현 → 배치 코드를 수정 없이 씀
"""
from app.domain.models import Course, Duty, DutyCourseLink, Job, RoadmapCourse
from app.repositories.graph_repository import InMemoryGraphRepository, NodeType
from app.repositories.track_catalog import load_track_catalog

SEMESTERS = ["1-1", "1-2", "2-1", "2-2", "3-1", "3-2", "4-1", "4-2"]


class GraphRoadmapRepository:
    def __init__(self, graph: InMemoryGraphRepository):
        nodes = graph.nodes.values()
        key = lambda n: n.id.split(":", 1)[-1]
        required = graph.required_course_codes()
        try:                                   # 전체 과목 461개 (학점, 학년 포함)
            cat = load_track_catalog()
            self._courses = [
                Course(id=c.code, name=c.name, credit=c.credit, required=c.code in required,
                       semester=SEMESTERS[cat.semester_no(c.code) - 1] if cat.semester_no(c.code) else "")
                for c in cat.courses.values()
            ]
        except FileNotFoundError:              # 트랙 파일이 없으면 그래프 과목만
            self._courses = [
                Course(id=key(n), name=n.name, semester=n.semester, required=key(n) in required)
                for n in nodes if n.type == NodeType.COURSE
            ]
        self._jobs = [Job(id=key(n), name=n.name) for n in nodes if n.type == NodeType.JOB]
        self._duties = {key(n): Duty(id=key(n), name=n.name) for n in nodes if n.type == NodeType.SEGMENT}
        self._job_duties: dict[str, list[Duty]] = {}
        self._links: list[DutyCourseLink] = []
        self._processed_jobs: set[str] = set()
        self._processed_duties: set[str] = set()
        self._roadmaps: dict[tuple[str, int], dict[str, int]] = {}   # (직업, 트랙 세트 순위) → {과목: semester_no}
        self._job_tracks: dict[str, list[str]] = {}       # 직업 → 추천 트랙 이름

    # ---------------- 읽기 ----------------
    def find_job(self, name: str) -> Job | None:
        return next((j for j in self._jobs if j.name == name), None)

    def list_jobs(self) -> list[Job]:
        return list(self._jobs)

    def list_courses(self, semester: str | None = None) -> list[Course]:
        return [c for c in self._courses if semester is None or c.semester == semester]

    def list_job_duties(self, job_id: str) -> list[Duty]:
        return list(self._job_duties.get(job_id, []))

    def get_duties(self, duty_ids: list[str]) -> list[Duty]:
        return [self._duties[i] for i in duty_ids if i in self._duties]

    def list_links(self, duty_ids: list[str] | None = None, course_ids: list[str] | None = None) -> list[DutyCourseLink]:
        return [
            l for l in self._links
            if (duty_ids is None or l.duty_id in duty_ids) and (course_ids is None or l.course_id in course_ids)
        ]

    # ---------------- 분석 기록 (메모리) ----------------
    def is_job_processed(self, job_id: str) -> bool:
        return job_id in self._processed_jobs

    def is_duty_processed(self, duty_id: str) -> bool:
        return duty_id in self._processed_duties

    def save_job_duties(self, job_id: str, duties: list[Duty]) -> None:
        self._job_duties[job_id] = list(duties)

    def save_duty_links(self, duty_id: str, links: list[DutyCourseLink]) -> None:
        self._links = [l for l in self._links if l.duty_id != duty_id] + list(links)
        self._processed_duties.add(duty_id)

    def list_roadmap_courses(self, job_id: str) -> list[RoadmapCourse]:
        duty_ids = [d.id for d in self._job_duties.get(job_id, [])]
        weights: dict[str, float] = {}
        for l in self.list_links(duty_ids=duty_ids):
            weights[l.course_id] = max(weights.get(l.course_id, 0.0), l.weight)
        courses = {c.id: c for c in self._courses}
        return [
            RoadmapCourse(course_id=cid, credit=courses[cid].credit, semester_no=None,
                          required=courses[cid].required, weight=w)
            for cid, w in weights.items() if cid in courses
        ]

    def save_job_roadmap(self, job_id: str, placements: dict[str, int], job_rank: int = 1) -> None:
        self._roadmaps[(job_id, job_rank)] = dict(placements)

    def get_job_roadmap(self, job_id: str, job_rank: int = 1) -> dict[str, int]:
        return dict(self._roadmaps.get((job_id, job_rank), {}))

    def has_job_roadmap(self, job_id: str, job_rank: int = 1) -> bool:
        return (job_id, job_rank) in self._roadmaps

    def save_job_tracks(self, job_id: str, track_names: list[str]) -> None:
        self._job_tracks[job_id] = list(track_names)

    def list_job_tracks(self, job_id: str) -> list[str]:
        return list(self._job_tracks.get(job_id, []))

    def mark_job_processed(self, job_id: str) -> None:
        self._processed_jobs.add(job_id)
