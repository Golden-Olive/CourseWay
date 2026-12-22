import json
import re

from app.helpers.config import COURSES_JSON
from .io_utils import check_edge_endpoints, write_edges, write_nodes


# courses.json의 belongs[].track 값 → (노드 종류, 엣지 종류, 노드 키)
GROUPS = {
    "전공/기타": ("track", "course_track", "track_code"),
    "교양": ("liberal_area", "course_liberal", "area_code"),
    "외부/학점인정": ("external_program", "course_external", "program_code"),
}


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


def classify(courses):
    """courses.json 목록을 (노드 {종류: 행}, 엣지 {종류: 행})으로 나눈다. 저장은 하지 않는다.

    모르는 구분이 있거나 같은 코드가 다른 이름·구분으로 나오면 ValueError.
    """
    course_rows, seen = [], {}
    nodes = {node: {} for node, _, _ in GROUPS.values()}
    edges = {edge: [] for _, edge, _ in GROUPS.values()}
    for c in courses:
        plan = pick_plan(c["plans"]) if c.get("plans") else {}
        topics = [(w.get("topic") or "").strip() for w in plan.get("weeks") or []]
        course_code = c["kwamokcode"].strip()
        course_rows.append({
            "course_code": course_code,
            "name": c["kwamokname"],
            "credit": to_int(c.get("hakjum")),
            "target_year": pick_year(c.get("plans") or {}),
            "overview": plan.get("overview") or "",
            "goal": plan.get("goal") or "",
            "weekly_topics": topics,
            "prerequisite_raw": plan.get("prerequisite") or "",
        })
        for b in c.get("belongs", []):
            code, name, category = b["major_code"], b["major_name"], b["track"]
            if category not in GROUPS:
                raise ValueError(f"과목 {course_code}: 모르는 구분 '{category}' (아는 값: {', '.join(GROUPS)})")
            first = seen.setdefault(code, (name, category))
            if first != (name, category):
                raise ValueError(f"코드 충돌 {code}: {first} / {(name, category)} (과목 {course_code})")
            node, edge, key = GROUPS[category]
            row = {key: code, "name": name}
            if node == "track":
                row["category"] = category
            nodes[node].setdefault(code, row)
            edges[edge].append({"src": course_code, "dst": code, "isu_type": b["isugubun"], "semester": b["semester"]})
    return {"course": course_rows, **{n: list(rows.values()) for n, rows in nodes.items()}}, edges


def build():
    """courses.json에서 과목·트랙·교양·외부 노드와 과목 엣지를 만들어 저장한다(교수 정보는 저장 안 함)."""
    with open(COURSES_JSON, encoding="utf-8") as f:
        courses = json.load(f)
    nodes, edges = classify(courses)   # 검사에 걸리면 아무것도 저장하지 않는다

    counts = [f"{name} {write_nodes(name, rows)}" for name, rows in nodes.items()]
    for node, edge, _ in GROUPS.values():
        n = write_edges(edge, edges[edge])
        counts.append(f"{edge} {n}(끊어진 엣지 {check_edge_endpoints(edge, 'course', node)})")
    print(", ".join(counts))


if __name__ == "__main__":
    build()
