"""courses.json을 CourseCatalog로 바꾼다.

과목 하나 = {kwamokcode, kwamokname, hakjum, belongs: [...], plans: {plan_key: 계획서}}
- belongs[]: 학기별 소속 (major_code = 트랙 코드, isugubun = 이수구분 약어)
- plans: 분반별 강의계획서. plan_key 앞 5자리가 개설 학기(20261)
문자열에 섞인 HTML 엔티티(&#46; 등)는 풀어서 넣는다.
"""
import html
import json
import re

from app.batch.base_data import CATEGORY_OF_ISU, CATEGORY_ORDER   # 이수구분 → category 규칙은 한 곳에서 관리
from app.helpers.config import COURSES_JSON

from .records import CourseCatalog, CourseRecord, MembershipRecord, SectionRecord

DEFAULT_CATEGORY = "일반선택"
GRADE_FIELDS = ("attendance", "midterm", "final", "assignment", "presentation", "attitude")
WEEK_FLAGS = ("T", "PT", "P", "D", "AI", "PBL")
TRUE_VALUES, FALSE_VALUES = {"Y", "1"}, {"N", "0", ""}
NO_YEAR = {"", "전학년", "학년"}   # 전학년이거나 학년을 모름 → NULL


def _text(value) -> str | None:
    s = html.unescape(str(value)).strip() if value is not None else ""
    return s or None


def _int(value, what, where) -> int:
    s = str(value if value is not None else "").strip()
    if not s:
        return 0
    if not s.isdigit():
        raise ValueError(f"{where}: {what}가 숫자가 아님 ({value!r})")
    return int(s)


def _bool(value, what, where) -> bool:
    s = str(value if value is not None else "").strip().upper()
    if s in TRUE_VALUES:
        return True
    if s in FALSE_VALUES:
        return False
    raise ValueError(f"{where}: {what} 값을 모름 ({value!r}, Y/N 또는 1/0이어야 함)")


def parse_target_year(value, where="") -> int | None:
    """'3학년' → 3, '전학년'·'학년'·빈 값 → None. 그 밖의 값은 오류."""
    s = str(value or "").strip()
    if s in NO_YEAR:
        return None
    m = re.fullmatch(r"([1-6])학년", s)
    if not m:
        raise ValueError(f"{where}: 대상 학년을 모름 ({value!r})")
    return int(m.group(1))


def category_of(isugubun: str) -> str:
    return CATEGORY_OF_ISU.get((isugubun or "").strip(), DEFAULT_CATEGORY)


def _week(w: dict) -> dict:
    """원본 주차 → {week, topic, t, pt, p, d, ai, pbl}. 빈 플래그는 null, 값은 원본(Y/N) 그대로."""
    row = {"week": w.get("week"), "topic": _text(w.get("topic"))}
    for flag in WEEK_FLAGS:
        row[flag.lower()] = (str(w.get(flag) or "").strip() or None)
    return row


class CoursesJsonSource:
    def __init__(self, json_path=COURSES_JSON):
        self.json_path = json_path

    def catalog(self) -> CourseCatalog:
        with open(self.json_path, encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, list):
            raise ValueError(f"{self.json_path}: 최상위가 과목 목록(배열)이 아님")
        courses, memberships, sections = [], [], []
        for i, c in enumerate(data):
            code = str(c.get("kwamokcode") or "").strip()
            where = f"{i + 1}번째 과목 {code or '(코드 없음)'}"
            name = _text(c.get("kwamokname"))
            if not code or not name:
                raise ValueError(f"{where}: 과목코드·과목명이 비어 있음")
            plans = c.get("plans") or {}
            course_sections = [self._section(key, code, p, f"{where} 계획서 {key}") for key, p in plans.items()]
            sections.extend(course_sections)
            courses.append(CourseRecord(
                code=code, name=name,
                credits=_int(c.get("hakjum"), "학점", where) if str(c.get("hakjum") or "").strip() else None,
                description=self._description(course_sections)))
            memberships.extend(self._memberships(code, c.get("belongs") or [], where))
        return CourseCatalog(tuple(courses), tuple(memberships), tuple(sections))

    @staticmethod
    def _description(sections: list[SectionRecord]) -> str | None:
        """가장 최근 학기 계획서의 과목 개요 (없으면 None)."""
        for s in sorted(sections, key=lambda s: s.semester, reverse=True):
            if s.overview:
                return s.overview
        return None

    @staticmethod
    def _memberships(code, belongs, where) -> list[MembershipRecord]:
        """같은 트랙이 학기별로 여러 번 나오면 필수 쪽 category 하나만 남긴다."""
        best: dict[str, str] = {}
        for b in belongs:
            track = str(b.get("major_code") or "").strip()
            if not track:
                raise ValueError(f"{where}: belongs에 major_code가 비어 있음")
            category = category_of(b.get("isugubun"))
            if track not in best or CATEGORY_ORDER.index(category) < CATEGORY_ORDER.index(best[track]):
                best[track] = category
        return [MembershipRecord(code, track, category) for track, category in best.items()]

    @staticmethod
    def _section(key, code, p, where) -> SectionRecord:
        key = str(key).strip()
        grading = p.get("grading") or {}
        section = str(p.get("section") or "").strip()
        if not section:
            raise ValueError(f"{where}: 분반이 비어 있음")
        return SectionRecord(
            plan_key=key, course_code=code, semester=key[:5], section=section,
            name=_text(p.get("name")) or "",
            credit_type=_text(p.get("credit_and_type")),
            target_year=parse_target_year(p.get("target_year"), where),
            time_room=_text(p.get("time_room")),
            professor=_text(p.get("professor")),
            department=_text(p.get("department")),
            overview=_text(p.get("overview")),
            goal=_text(p.get("goal")),
            prerequisite=_text(p.get("prerequisite")),
            textbook=_text(p.get("textbook")),
            reference=_text(p.get("reference")),
            **{f"grade_{g}": _int(grading.get(g), f"성적 비율 {g}", where) for g in GRADE_FIELDS},
            uses_ai=_bool(p.get("uses_ai"), "uses_ai", where),
            pbl=_bool(p.get("pbl"), "pbl", where),
            english_class=_bool(p.get("english_class"), "english_class", where),
            capstone=_bool(p.get("capstone"), "capstone", where),
            outcomes=tuple(t for t in (_text(o) for o in p.get("outcomes") or []) if t),
            weeks=tuple(_week(w) for w in p.get("weeks") or []),
        )
