from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = BACKEND_DIR / "input"
GRAPH_DIR = BACKEND_DIR / "output"
NODES_DIR = GRAPH_DIR / "nodes"
EDGES_DIR = GRAPH_DIR / "edges"
REPORTS_DIR = GRAPH_DIR / "reports"
WORK_DIR = GRAPH_DIR / "work"
CHUNKS_PATH = WORK_DIR / "chunks.parquet"

COURSES_JSON = DATA_DIR / "courses.json"
STUDENTS_JSON = DATA_DIR / "students_fake.json"   # 가상 학생 데이터 (지식 그래프에는 쓰이지 않음)
DEMO_STUDENT_PASSWORD = "test1234"                # 가상 학생 초기 비밀번호 (app.user_import가 해시로만 DB에 저장, 로그인은 DB 해시로 확인)
JOB_ANALYSIS_JSON = DATA_DIR / "job_analysis_fake.json"   # 가상 직무분석 데이터 (지식 그래프에는 쓰이지 않음)
NCS_KSA_CSV = DATA_DIR / "ncs_ksa_ability_attitude.csv"
NCS_CLPOS_CSV = DATA_DIR / "ncs_clpos_unit.csv"
NCS_JOB_TITLES_CSV = DATA_DIR / "ncs_job_titles.csv"
NCS_JOB_TITLES_MAP_CSV = DATA_DIR / "ncs_job_titles_map.csv"
HSPORTAL_PROGRAMS_CSV = DATA_DIR / "hsportal_programs.csv"   # 비교과 통합 파일: 포털 모집 중·예정(포털 id) + 이미 끝난 가상 프로그램(id 900001~)
NCS_COMMON_COMPETENCY_CSV = DATA_DIR / "ncs_common_competency.csv"   # NCS 직업기초능력 (영역 → 하위능력 → 요소)

# 분야(상위 분야) 입력: 사람이 확정한 CSV. field_top.csv가 분야 목록의 유일한 출처이다(코드에 분야 이름을 적지 않는다).
FIELDS_DIR = DATA_DIR / "fields"
FIELD_TOP_CSV = FIELDS_DIR / "field_top.csv"             # field_id, 이름, 정의, ..., 내 수정
FIELD_OVERRIDE_CSV = FIELDS_DIR / "field_override.csv"   # 사람이 확정한 과목 분야(LLM 결과보다 우선)
FIELD_DRAFT_CSV = FIELDS_DIR / "course_field_draft.csv"  # (선택) 정확도 비교용 초안

# 학부(department)-트랙 매핑표. 열: group, name, kind, track_code, note (kind=구분 행은 교양/외부 분류 행)
DEPTS_TRACKS_CSV = DATA_DIR / "hansung_depts_tracks.csv"



def test_suffix(test):
    """시험 모드(--test)면 파일 이름에 붙일 '_test'를, 아니면 빈 문자열을 돌려준다."""
    return "_test" if test else ""


def candidates_path(test=False):
    """retrieve가 저장하고 judge가 읽는 후보 파일 경로(시험 모드는 따로 저장)."""
    return WORK_DIR / f"candidates{test_suffix(test)}.parquet"


def judge_cache_path(test=False):
    """judge의 판단 캐시 파일 경로."""
    return WORK_DIR / f"judge_cache{test_suffix(test)}.jsonl"


def course_element_path(test=False):
    """judge가 만드는 과목-요소 엣지 파일 경로."""
    return EDGES_DIR / f"course_element{test_suffix(test)}.parquet"


def course_element_stage1_path(test=False):
    """judge(1단계)가 만든 과목-요소 엣지의 보존본. verify가 이 파일을 읽어 점검한 뒤 course_element를 다시 쓴다."""
    return EDGES_DIR / f"course_element_stage1{test_suffix(test)}.parquet"


def verify_cache_path(test=False):
    """verify(2단계 점검)의 판단 캐시 파일 경로."""
    return WORK_DIR / f"verify_cache{test_suffix(test)}.jsonl"


def course_unit_path(test=False):
    """aggregate가 만드는 과목-능력단위 엣지 파일 경로."""
    return EDGES_DIR / f"course_unit{test_suffix(test)}.parquet"


def field_cache_path():
    """assign_fields(과목→분야 LLM 판단)의 캐시 파일 경로. 한 줄씩 이어 쓰는 jsonl."""
    return WORK_DIR / "field_cache.jsonl"


def course_field_primary_path(test=False):
    """assign_fields가 만드는 과목-주 분야 엣지 파일 경로(일부 과목만 돌린 시험 모드는 _test 파일)."""
    return EDGES_DIR / f"course_field_primary{test_suffix(test)}.parquet"


def embed_dir(model):
    """임베딩 모델마다 따로 쓰는 폴더 경로(모델 이름이 비어 있으면 _unset)."""
    return WORK_DIR / "embeddings" / (model or "_unset")


# 능력단위코드 앞 10자리만 키로 쓴다(뒤 _19v4 같은 버전 접미사는 파일마다 다를 수 있음)
UNIT_CODE_LEN = 10

# 저장 형식은 parquet이다(판단 캐시 judge_cache·verify_cache만 한 줄씩 이어쓰는 jsonl).
# types: 열 이름 → 타입 문자열. str / int / float / bool, list[타입], struct{이름:타입,...} 를 쓴다.
# 값이 전부 비어 있는 열도 항상 같은 타입으로 저장되도록 모든 열의 타입을 적어 둔다.

# 과목-요소 엣지(judge 결과)의 열 타입
COURSE_ELEMENT_TYPES = dict(
    course_code="str", element_key="str", unit_code="str", score="int", evidence="str", best_sim="float",
    hit_weeks="list[int]", judge_model="str", prompt_version="str", score1="int", verify_version="str",
)

# 노드 정의: 파일명, 키 속성, 전체 속성(저장 순서), 리스트 속성, 열 타입
NODE_SCHEMAS = {
    "course": dict(
        file="course.parquet", key=["course_code"],
        fields=["course_code", "name", "credit", "target_year",
                "overview", "goal", "weekly_topics", "prerequisite_raw"],
        lists=["weekly_topics"],
        types=dict(course_code="str", name="str", credit="int", target_year="int", overview="str", goal="str",
                   weekly_topics="list[str]", prerequisite_raw="str"),
    ),
    "track": dict(
        file="track.parquet", key=["track_code"],
        fields=["track_code", "name", "category"], lists=[],
        types=dict(track_code="str", name="str", category="str"),
    ),
    "liberal_area": dict(      # 교양 4개(교양필수, 선택필수교양, 일반교양, 일반선택). 학부 트랙이 아니라 교양 구분
        file="liberal_area.parquet", key=["area_code"],
        fields=["area_code", "name"], lists=[],
        types=dict(area_code="str", name="str"),
    ),
    "external_program": dict(  # 외부/학점인정 4개(C&C School, SAP 비즈니스 아카데미 등)
        file="external_program.parquet", key=["program_code"],
        fields=["program_code", "name"], lists=[],
        types=dict(program_code="str", name="str"),
    ),
    "department": dict(        # 학부 단위. dept_id는 표의 group 이름 그대로. kind는 학부 / 학부묶음(이름이 …대학인 묶음)
        file="department.parquet", key=["dept_id"],
        fields=["dept_id", "name", "kind"], lists=[],
        types=dict(dept_id="str", name="str", kind="str"),
    ),
    "field": dict(
        file="field.parquet", key=["field_id"],
        fields=["field_id", "name", "level", "parent_id", "description", "aliases", "source"],
        lists=["aliases"],
        types=dict(field_id="str", name="str", level="str", parent_id="str", description="str",
                   aliases="list[str]", source="str"),
    ),
    "topic": dict(
        file="topic.parquet", key=["topic_id"],
        fields=["topic_id", "name"], lists=[],
        types=dict(topic_id="str", name="str"),
    ),
    "job": dict(
        file="job.parquet", key=["job_id"],
        fields=["job_id", "name"], lists=[],
        types=dict(job_id="str", name="str"),
    ),
    "segment": dict(
        file="segment.parquet", key=["segment_code"],
        fields=["segment_code", "name", "large_name", "middle_name", "small_name"], lists=[],
        types=dict(segment_code="str", name="str", large_name="str", middle_name="str", small_name="str"),
    ),
    "unit": dict(
        file="unit.parquet", key=["unit_code"],
        fields=["unit_code", "name", "level", "full_code"], lists=[],
        types=dict(unit_code="str", name="str", level="int", full_code="str"),
    ),
    "element": dict(
        file="element.parquet", key=["element_key"],
        fields=["element_key", "unit_code", "element_no", "name",
                "performance_criteria", "knowledge", "skills", "attitude"],
        lists=["performance_criteria", "knowledge", "skills", "attitude"],
        types=dict(element_key="str", unit_code="str", element_no="int", name="str", performance_criteria="list[str]",
                   knowledge="list[str]", skills="list[str]", attitude="list[str]"),
    ),
}

# 엣지 정의: src/dst는 노드 키, 나머지는 엣지 속성
EDGE_SCHEMAS = {
    "course_track": dict(
        file="course_track.parquet", key=["src", "dst", "semester"],
        fields=["src", "dst", "isu_type", "semester"], lists=[],
        types=dict(src="str", dst="str", isu_type="str", semester="str"),
    ),
    "course_liberal": dict(    # 과목 → 교양 구분. 열은 course_track과 같다
        file="course_liberal.parquet", key=["src", "dst", "semester"],
        fields=["src", "dst", "isu_type", "semester"], lists=[],
        types=dict(src="str", dst="str", isu_type="str", semester="str"),
    ),
    "course_external": dict(   # 과목 → 외부/학점인정 과정. 열은 course_track과 같다
        file="course_external.parquet", key=["src", "dst", "semester"],
        fields=["src", "dst", "isu_type", "semester"], lists=[],
        types=dict(src="str", dst="str", isu_type="str", semester="str"),
    ),
    "dept_track": dict(        # 학부 → 트랙. src=dept_id, dst=track_code, note는 표의 비고(없으면 빈 문자열)
        file="dept_track.parquet", key=["src", "dst"],
        fields=["src", "dst", "note"], lists=[],
        types=dict(src="str", dst="str", note="str"),
    ),
    "job_segment": dict(
        file="job_segment.parquet", key=["src", "dst"],
        fields=["src", "dst"], lists=[],
        types=dict(src="str", dst="str"),
    ),
    "job_unit": dict(
        file="job_unit.parquet", key=["src", "dst"],
        fields=["src", "dst", "title_levels", "title_ids", "title_names"],
        lists=["title_levels", "title_ids", "title_names"],
        types=dict(src="str", dst="str", title_levels="list[int]", title_ids="list[str]", title_names="list[str]"),
    ),
    "segment_unit": dict(
        file="segment_unit.parquet", key=["src", "dst"],
        fields=["src", "dst"], lists=[],
        types=dict(src="str", dst="str"),
    ),
    "unit_element": dict(
        file="unit_element.parquet", key=["src", "dst"],
        fields=["src", "dst", "element_no"], lists=[],
        types=dict(src="str", dst="str", element_no="int"),
    ),
    "course_unit": dict(
        file="course_unit.parquet", key=["src", "dst"],
        fields=["src", "dst", "coverage", "max_score", "weight", "mean_score",
                "n_high", "n_scored", "n_elements", "top_elements"],
        lists=["top_elements"],
        types=dict(src="str", dst="str", coverage="float", max_score="int", weight="float", mean_score="float",
                   n_high="int", n_scored="int", n_elements="int",
                   top_elements="list[struct{element_key:str,name:str,score:int,evidence:str}]"),
    ),
    # 과목 → 상위 분야. 과목당 정확히 1개. source는 llm(assign_fields) 또는 human(field_override.csv).
    "course_field_primary": dict(
        file="course_field_primary.parquet", key=["src"],
        fields=["src", "dst", "second_choice", "confidence", "reason", "source", "model", "prompt_version"],
        lists=[],
        types=dict(src="str", dst="str", second_choice="str", confidence="str", reason="str", source="str",
                   model="str", prompt_version="str"),
    ),
}
