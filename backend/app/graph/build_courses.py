import json

from .config import COURSES_JSON
from .io_utils import check_edge_endpoints, write_edges, write_nodes


def pick_plan(plans):
    """분반 여러 개 중 개요+목표가 가장 긴 계획서를 대표로 고른다."""
    return max(plans.values(), key=lambda p: len(p.get("overview") or "") + len(p.get("goal") or ""))


def to_int(value):
    """학점 문자열을 정수로 바꾸고 숫자가 아니면 None을 돌려준다."""
    s = str(value).strip()
    return int(s) if s.isdigit() else None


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
