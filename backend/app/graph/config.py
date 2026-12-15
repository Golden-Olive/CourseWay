from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = BACKEND_DIR / "data"
GRAPH_DIR = BACKEND_DIR / "graph"
NODES_DIR = GRAPH_DIR / "nodes"
EDGES_DIR = GRAPH_DIR / "edges"
REPORTS_DIR = GRAPH_DIR / "reports"

COURSES_JSON = DATA_DIR / "courses.json"
NCS_KSA_CSV = DATA_DIR / "ncs_ksa_ability_attitude.csv"
NCS_CLPOS_CSV = DATA_DIR / "ncs_clpos_unit.csv"
NCS_JOB_TITLES_CSV = DATA_DIR / "ncs_job_titles.csv"
NCS_JOB_TITLES_MAP_CSV = DATA_DIR / "ncs_job_titles_map.csv"

# 능력단위코드 앞 10자리만 키로 쓴다(뒤 _19v4 같은 버전 접미사는 파일마다 다를 수 있음)
UNIT_CODE_LEN = 10

# 노드 정의: 파일명, 키 속성, 전체 속성(저장 순서), 리스트 속성
NODE_SCHEMAS = {
    "course": dict(
        file="course.jsonl", key=["course_code"],
        fields=["course_code", "name", "credit", "overview", "goal", "weekly_topics", "prerequisite_raw"],
        lists=["weekly_topics"],
    ),
    "track": dict(
        file="track.jsonl", key=["track_code"],
        fields=["track_code", "name", "category"], lists=[],
    ),
    "topic": dict(
        file="topic.jsonl", key=["topic_id"],
        fields=["topic_id", "name"], lists=[],
    ),
    "job": dict(
        file="job.jsonl", key=["job_id"],
        fields=["job_id", "name"], lists=[],
    ),
    "segment": dict(
        file="segment.jsonl", key=["segment_code"],
        fields=["segment_code", "name", "large_name", "middle_name", "small_name"], lists=[],
    ),
    "unit": dict(
        file="unit.jsonl", key=["unit_code"],
        fields=["unit_code", "name", "level", "full_code"], lists=[],
    ),
    "element": dict(
        file="element.jsonl", key=["element_key"],
        fields=["element_key", "unit_code", "element_no", "name",
                "performance_criteria", "knowledge", "skills", "attitude"],
        lists=["performance_criteria", "knowledge", "skills", "attitude"],
    ),
}

# 엣지 정의: src/dst는 노드 키, 나머지는 엣지 속성
EDGE_SCHEMAS = {
    "course_track": dict(
        file="course_track.jsonl", key=["src", "dst", "semester"],
        fields=["src", "dst", "isu_type", "semester"], lists=[],
    ),
    "job_segment": dict(
        file="job_segment.jsonl", key=["src", "dst"],
        fields=["src", "dst"], lists=[],
    ),
    "job_unit": dict(
        file="job_unit.jsonl", key=["src", "dst"],
        fields=["src", "dst", "title_levels", "title_ids", "title_names"],
        lists=["title_levels", "title_ids", "title_names"],
    ),
    "segment_unit": dict(
        file="segment_unit.jsonl", key=["src", "dst"],
        fields=["src", "dst"], lists=[],
    ),
    "unit_element": dict(
        file="unit_element.jsonl", key=["src", "dst"],
        fields=["src", "dst", "element_no"], lists=[],
    ),
}
