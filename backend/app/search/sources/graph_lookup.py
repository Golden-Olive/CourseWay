"""지식그래프 조회 (Adapter): 그래프 파일 → 검색이 쓰기 쉬운 형태
- DB에 비어 있는 값(권장 학기, 선수 과목, 트랙, 설명, 직무 관련 과목·능력단위)을 채울 때와 DB에 없는 과목을 찾을 때만 씀
- 파일이 없거나 못 읽으면 None/빈 값 → DB 값만 사용
"""
import logging
from functools import cached_property

from app.helpers.config import GRAPH_DIR
from app.repositories.graph_files import read_rows
from app.repositories.graph_repository import GraphRepository, get_graph
from app.repositories.search_repository import CourseDetail
from app.repositories.track_catalog import TrackCatalog, load_track_catalog

from ..presenters.cards import ISU_CATEGORY
from ..understand.entity_search import EntityResolver

logger = logging.getLogger(__name__)


class GraphLookup:
    @cached_property
    def repo(self) -> GraphRepository | None:
        """지식그래프 (직무 → 능력단위 → 과목). 파일이 없으면 None"""
        try:
            return get_graph()
        except Exception as e:
            logger.warning("    [검색] 지식그래프를 못 읽음 → DB 값만 사용 (%s)", e)
            return None

    @cached_property
    def catalog(self) -> TrackCatalog | None:
        """그래프 파일의 과목·트랙 (학년, 개설 학기, 이수구분, 선수 과목). 파일이 없으면 None"""
        try:
            return load_track_catalog()
        except Exception as e:
            logger.warning("    [검색] 지식그래프 과목 파일을 못 읽음 → DB 값만 사용 (%s)", e)
            return None

    @cached_property
    def course_resolver(self) -> EntityResolver:
        return EntityResolver(sorted({c.name for c in self.catalog.courses.values()}) if self.catalog else [], group_ok=True)

    def codes(self, course_name: str) -> list[str]:
        """이름이 같은 그래프 과목 code (학과마다 학수번호가 다를 수 있음)"""
        if self.catalog is None:
            return []
        return [code for code, c in self.catalog.courses.items() if c.name == course_name]

    def semesters(self, codes: list[str]) -> list[int]:
        """그래프의 학년 + 개설 학기 → semester_no 목록 (학년이나 개설 학기를 모르면 뺌)"""
        cat, out = self.catalog, set()
        for code in codes:
            c = cat.courses.get(code) if cat else None
            if c is None or c.year is None:
                continue
            for _, _, term in cat.tracks_of_course(code):
                if term in (1, 2):
                    out.add((c.year - 1) * 2 + term)
        return sorted(out)

    @cached_property
    def descriptions(self) -> dict[str, str]:
        """그래프 과목 설명 (과목 개요 원문, DB에 없는 과목용)"""
        try:
            return {
                r["course_code"].strip(): (r.get("overview") or "").strip()
                for r in read_rows(GRAPH_DIR / "nodes" / "course") if r.get("course_code")
            }
        except Exception as e:
            logger.warning("    [검색] 그래프 과목 설명을 못 읽음 (%s)", e)
            return {}

    def variant(self, code: str) -> CourseDetail | None:
        """그래프 과목 하나(학수번호)의 정보"""
        cat = self.catalog
        c = cat.courses.get(code) if cat else None
        if c is None:
            return None
        tracks = sorted({(cat.tracks[t].name, ISU_CATEGORY.get(isu, isu))
                         for t, isu, _ in cat.tracks_of_course(code) if t in cat.tracks})
        prereqs = sorted({cat.courses[p].name for p in cat.prerequisites(code) if p in cat.courses})
        return CourseDetail(code, c.name, c.credit, self.descriptions.get(code) or None,
                            self.semesters([code]), tracks, prereqs)

    def course_variants(self, course_name: str) -> list[CourseDetail]:
        """그래프만으로 만든 과목 정보 (학수번호별, DB에 없는 과목용)"""
        return [v for code in sorted(self.codes(course_name)) if (v := self.variant(code))]
