"""과목 이수구분·설명 (backend/input/courses.json에서 읽음)

- 과목마다 belongs[] = 소속(트랙·학부·교양)별 이수구분(isugubun)이 들어 있음
    예) 데이터베이스 → 모바일소프트웨어트랙 전선, 빅데이터트랙 전선, 웹공학트랙 전선, 컴퓨터공학부 전선 ...
- DB course_tracks.category는 이 값을 줄인 것이라(전기가 전공선택으로 합쳐짐) 이수구분은 이 파일을 기준으로 함
- 설명은 plans[].overview(강의계획서 개요) 전체, 문자 코드(&#46; 등)는 풀고 공백만 정리해서 돌려줌 (화면 카드 안에서 스크롤로 봄)
- 서버가 켜질 때 한 번 읽음 (파일이 없거나 형식이 틀리면 만들 때 오류)
"""
import html
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

LIBERAL = "교양"
MAJOR = "전공/기타"
# 이수구분 표기 통일 (MD전선 = 전선)
NORMALIZE = {"MD전선": "전선"}


# ======================================================================
# 과목 한 개
#   - majors : {트랙·학부 이름: 이수구분} (belongs 중 구분이 전공/기타·외부인 것)
#   - liberal: 교양 과목이면 그 이수구분 (교필, 선필교, 일교, 일선), 아니면 None
# ======================================================================
@dataclass(frozen=True)
class CourseInfo:
    code: str
    majors: dict[str, str]
    liberal: str | None
    description: str


class CourseCatalog(Protocol):
    def kinds(self, code: str, tracks: list[str]) -> list[tuple[int | None, str]]:
        """과목의 이수구분 [(트랙 번호, 이수구분)]. 트랙 번호는 tracks 안의 순서(0부터), 교양·추천 트랙 밖이면 None"""

    def description(self, code: str) -> str:
        """과목 설명 (없으면 빈 문자열)"""


class JsonCourseCatalog:
    def __init__(self, path: Path):
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        self._courses = {c["kwamokcode"]: self._parse(c) for c in data}

    @staticmethod
    def _parse(raw: dict) -> CourseInfo:
        majors: dict[str, str] = {}
        liberal = None
        for b in raw.get("belongs", []):
            kind = NORMALIZE.get(b["isugubun"], b["isugubun"])
            if b.get("track") == LIBERAL:
                liberal = liberal or kind
            else:
                majors.setdefault(b["major_name"], kind)
        overview = next((p["overview"] for p in (raw.get("plans") or {}).values() if p.get("overview")), "")
        text = " ".join(html.unescape(overview).split())
        return CourseInfo(code=raw["kwamokcode"], majors=majors, liberal=liberal, description=text)

    # ------------------------------------------------------------------
    # 이수구분 (추천 트랙 기준)
    #   1. 추천 트랙(앞이 1트랙)에 속한 과목이면 그 트랙마다 [(번호, 이수구분)]
    #   2. 아니면 교양 과목이면 [(None, 교양 이수구분)]
    #   3. 아니면 다른 트랙·학부의 첫 이수구분 [(None, 이수구분)] (추천 트랙 밖의 전공 과목)
    #   4. 파일에 없는 과목이면 []
    # ------------------------------------------------------------------
    def kinds(self, code: str, tracks: list[str]) -> list[tuple[int | None, str]]:
        info = self._courses.get(code)
        if info is None:
            return []
        matched = [(i, info.majors[t]) for i, t in enumerate(tracks) if t in info.majors]
        if matched:
            return matched
        if info.liberal:
            return [(None, info.liberal)]
        if info.majors:
            return [(None, next(iter(info.majors.values())))]
        return []

    def description(self, code: str) -> str:
        info = self._courses.get(code)
        return info.description if info else ""
