import re
from collections import Counter

from app.helpers.config import CHUNKS_PATH, NODES_DIR
from .io_utils import check_rows, read_rows, write_rows

CHUNK_SCHEMA = dict(
    key=["chunk_id"],
    fields=["chunk_id", "kind", "course_code", "element_key", "unit_code", "week", "text"],
    lists=[],
    types=dict(chunk_id="str", kind="str", course_code="str", element_key="str", unit_code="str", week="int", text="str"),
)

# 주제가 이 단어들(과 숫자·기호)뿐이면 내용 없는 주차로 본다
EMPTY_WORDS = ["중간고사", "기말고사", "중간시험", "기말시험", "중간평가", "기말평가", "휴강", "보강",
               "시험", "평가", "고사", "중간", "기말", "없음", "기간"]
EMPTY_RE = re.compile("|".join(EMPTY_WORDS))
FILLER_RE = re.compile(r"[\W\d_]|주차|주|차|및|등")


def is_empty_topic(topic):
    """주차 주제가 비었거나 휴강·시험 같은 단어만으로 되어 있는지 판단한다."""
    t = (topic or "").strip()
    return not t or not FILLER_RE.sub("", EMPTY_RE.sub("", t))


def join_text(parts):
    """빈 조각을 빼고 줄바꿈으로 이어 붙인다(원문은 그대로 둠)."""
    return "\n".join(p for p in parts if p and p.strip())


def element_chunks():
    """요소 노드마다 능력단위 이름+요소명+수행준거+지식+기술(태도 제외)을 이은 조각을 만든다."""
    unit_names = {u["unit_code"]: u["name"] for u in read_rows(NODES_DIR / "unit.parquet")}
    for e in read_rows(NODES_DIR / "element.parquet"):
        text = join_text([unit_names[e["unit_code"]], e["name"]]
                         + e["performance_criteria"] + e["knowledge"] + e["skills"])
        yield {"chunk_id": f"el:{e['element_key']}", "kind": "element", "course_code": None,
               "element_key": e["element_key"], "unit_code": e["unit_code"], "week": None, "text": text}


def course_chunks():
    """과목마다 개요·목표 조각 1개와 내용 있는 주차별 주제 조각들을 만든다."""
    for c in read_rows(NODES_DIR / "course.parquet"):
        code, base = c["course_code"], {"element_key": None, "unit_code": None}
        if (c["overview"] or "").strip() or (c["goal"] or "").strip():
            yield {"chunk_id": f"co:{code}:overview", "kind": "overview", "course_code": code, "week": None,
                   "text": join_text([c["name"], c["overview"], c["goal"]]), **base}
        for i, topic in enumerate(c["weekly_topics"], 1):
            if is_empty_topic(topic):
                continue
            yield {"chunk_id": f"co:{code}:w{i}", "kind": "week", "course_code": code, "week": i,
                   "text": join_text([c["name"], topic]), **base}


def build():
    """요소·과목 조각을 만들어 형식 검사 후 work/chunks.parquet에 저장하고 종류별 개수를 출력한다."""
    rows = check_rows(list(element_chunks()) + list(course_chunks()), CHUNK_SCHEMA, "chunks")
    write_rows(CHUNKS_PATH, rows, CHUNK_SCHEMA["types"])
    print("조각 개수:", dict(Counter(r["kind"] for r in rows)), "합계", len(rows))


if __name__ == "__main__":
    build()
