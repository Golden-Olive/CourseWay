import json
import re

from app.helpers.config import COURSES_JSON
from .io_utils import check_edge_endpoints, write_edges, write_nodes


def pick_plan(plans):
    """분반 여러 개 중 개요+목표가 가장 긴 계획서를 대표로 고른다."""
    return max(plans.values(), key=lambda p: len(p.get("overview") or "") + len(p.get("goal") or ""))


def to_int(value):
    """학점 문자열을 정수로 바꾸고 숫자가 아니면 None을 돌려준다."""
    s = str(value).strip()
    return int(s) if s.isdigit() else None


def parse_year(text):
    """대상학년 문자열이 '3학년'처럼 학년 하나를 가리키면 그 숫자를, '전학년'이거나 숫자가 없으면 None을 돌려준다."""
    m = re.fullmatch(r"\s*([1-6])\s*학년\s*", text or "")
    return int(m.group(1)) if m else None


def pick_year(plans):
    """과목의 학년을 정한다. 모든 분반이 같은 한 학년이면 그 숫자, 아니면(전학년·값 없음·분반마다 다름) None."""
    years = {parse_year(p.get("target_year")) for p in plans.values()}
    return years.pop() if len(years) == 1 else None


def build():
    """courses.json에서 과목·트랙 노드와 과목-트랙 엣지를 만들어 저장한다(교수 정보는 저장 안 함)."""
    with open(COURSES_JSON, encoding="utf-8") as f:
        courses = json.load(f)

    course_rows, tracks, edges = [], {}, []
    for c in courses:
        plan = pick_plan(c["plans"]) if c.get("plans") else {}
        topics = [(w.get("topic") or "").strip() for w in plan.get("weeks") or []]
        course_rows.append({
            "course_code": c["kwamokcode"].strip(),
            "name": c["kwamokname"],
            "credit": to_int(c.get("hakjum")),
            "target_year": pick_year(c.get("plans") or {}),
            "overview": plan.get("overview") or "",
            "goal": plan.get("goal") or "",
            "weekly_topics": topics,
            "prerequisite_raw": plan.get("prerequisite") or "",
        })
        for b in c.get("belongs", []):
            tracks.setdefault(b["major_code"], {
                "track_code": b["major_code"], "name": b["major_name"], "category": b["track"],
            })
            edges.append({
                "src": c["kwamokcode"].strip(), "dst": b["major_code"],
                "isu_type": b["isugubun"], "semester": b["semester"],
            })

    n_course = write_nodes("course", course_rows)
    n_track = write_nodes("track", list(tracks.values()))
    n_edge = write_edges("course_track", edges)
    bad = check_edge_endpoints("course_track", "course", "track")
    print(f"course {n_course}, track {n_track}, course_track {n_edge}, 끊어진 엣지 {bad}")


if __name__ == "__main__":
    build()
