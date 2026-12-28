"""트랙 조합 데이터 구조 (직업 → 트랙 조합 추천 → 조합을 고르면 그 조합의 로드맵)

- 배치(app/batch)가 만들고, 저장소(app/repositories/track_combo_store.py)가 저장·읽기
- 저장소가 배치를 import하지 않도록 데이터 구조는 domain에 둠
- 조합 키(key): 트랙 코드를 정렬해서 + 로 이음 (예: "T01+T05") → 같은 조합이면 순서와 상관없이 같은 키
"""
import hashlib
from dataclasses import dataclass, field

SEMESTER_NAMES = ["1-1", "1-2", "2-1", "2-2", "3-1", "3-2", "4-1", "4-2"]


def combo_key(track_codes) -> str:
    return "+".join(sorted(track_codes))


def roadmap_hash(job_id: str, track_codes) -> str:
    """(직업, 트랙 세트) 로드맵의 해시 (SHA-256, 16진수 64자). 트랙 순서와 상관없이 같은 값
    - 직업 코드와 트랙 코드로만 만듦 (DB 번호·순위는 다시 분석하면 바뀔 수 있음)"""
    return hashlib.sha256(f"{job_id}|{combo_key(track_codes)}".encode("utf-8")).hexdigest()


# ======================================================================
# 조합을 추천한 근거 하나: "이 트랙에 이 직업 관련 과목이 들어 있음"
# ======================================================================
@dataclass(frozen=True)
class ComboEvidence:
    track_code: str
    track_name: str
    course_code: str
    course_name: str
    isu_type: str                  # 그 트랙에서의 이수구분 (전필, 전기, 전선 …)
    weight: float                  # 점수에 더한 값 (기여도 × 전필 보너스 × 확장 할인)
    duties: tuple[str, ...] = ()   # 이 과목을 뽑은 직무 이름
    how: str = "직업 관련"          # 직업 관련 (CRAG로 뽑은 과목) / 직무 그래프 확장


# ======================================================================
# 트랙 조합 하나 (화면: 추천 목록 한 줄)
#   - 트랙 세트: 트랙(이름이 …트랙) 2개 / 학과: 학과 1개 (DB tracks.kind)
# ======================================================================
@dataclass
class TrackCombo:
    key: str
    track_codes: list[str]
    track_names: list[str]
    score: float                                   # 두 트랙 점수의 합 (트랙 점수 = 그 트랙에 들어 있는 직업 관련 과목 기여도 합)
    rank: int = 0                                  # 1부터, 점수 높은 순서
    how: str = ""                                  # 후보 트랙을 고른 방법 (직업 관련 과목 / + 직무 그래프 확장 / + 비슷한 트랙)
    evidence: list[ComboEvidence] = field(default_factory=list)
    reason: str = ""                               # 추천 이유 설명 (LLM, 실패하면 코드가 만든 문장)
    reason_by: str = ""                            # llm / rule
    kind: str = "트랙"                              # 트랙 (트랙 2개 세트) / 학과 (학과 1개)
    missing_courses: list[str] = field(default_factory=list)   # 직업 관련 과목 중 이 조합에 없는 과목 이름 (DB evidence)


# ======================================================================
# 트랙 선택 → 직업 추천 (직업 선택 → 트랙 세트 추천의 반대 방향)
#   - 근거 하나: "고른 트랙의 이 과목이 이 직업의 이 직무에 기여함" (그래프 경로, LLM 없음)
# ======================================================================
@dataclass(frozen=True)
class JobEvidence:
    track_code: str
    track_name: str
    course_code: str
    course_name: str
    isu_type: str                  # 그 트랙에서의 이수구분
    weight: float                  # 점수에 더한 값 (과목의 직무 기여도 × 전필 보너스)
    duties: tuple[str, ...] = ()   # 이 과목이 기여하는 이 직업의 직무 이름


@dataclass
class JobMatch:
    job_id: str                                    # 직업 코드 (jobs.code, 그래프 job id)
    job_name: str
    score: float                                   # 근거 weight 합 (DB에는 1위 대비 비율 job_score 0~1)
    rank: int = 0                                  # 1부터, 점수 높은 순서 (DB track_rank)
    evidence: list[JobEvidence] = field(default_factory=list)
    reason: str = ""                               # 추천 이유 (LLM, 실패하면 코드가 만든 문장)
    reason_by: str = ""                            # llm / rule


# ======================================================================
# 조합을 골랐을 때 만든 로드맵 (처음 요청 때 만들고 저장, 다음부터는 저장한 것)
# ======================================================================
@dataclass
class ComboRoadmap:
    job_id: str
    combo_key: str
    track_names: list[str]
    placements: dict[str, int]                     # 과목 코드 → semester_no (1~8)
    reasons: dict[str, str]                        # 과목 코드 → 들어간 이유 (직업 관련, 교양필수, 트랙 필수, 웹 보충 …)
    semesters: list[dict] = field(default_factory=list)   # 화면용: [{semester, credits, courses: [{code, name, credit, reason}]}]
    fills: list[dict] = field(default_factory=list)       # 빈 학기 채우기 기록 (학기, 웹 검색어, 고른 과목, 근거)
    timings: dict = field(default_factory=dict)           # 만들 때 걸린 시간(초): compose_plan 과목 고르기·학기 배치, fill 빈 학기 채우기, total
    stored: bool = True                                   # 저장했는지 (세트를 DB에 붙이지 못하면 만들기만 하고 False)
