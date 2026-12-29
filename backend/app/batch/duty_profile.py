"""직무 설명 만들기: input의 NCS KSA 파일 → input/duty_profiles.jsonl (AI 호출 없음)

    python -m app.batch.duty_profile

직무(세분류) 하나당 한 줄: 직무명, 능력단위명, 지식, 기술
여러 직무에 흔하게 나오는 지식·기술(일정관리 등)은 엉뚱한 과목을 끌어오므로 뺌
"""
import csv
import json
from collections import Counter

from app.helpers.config import BACKEND_DIR

KSA_PATH = BACKEND_DIR / "input" / "ncs_ksa_ability_attitude.csv"
PROFILE_PATH = BACKEND_DIR / "input" / "duty_profiles.jsonl"

COMMON_RATIO = 0.01     # 전체 직무의 1% 넘게 나오는 지식·기술은 공통 항목으로 보고 뺌
MAX_ITEMS = 40          # 지식, 기술 각각 최대 개수
# 몇몇 직무에만 있어도 과목을 고르는 데 방해되는 관리·사무 항목
GENERIC_WORDS = ("일정관리", "일정 관리", "PMBOK", "문서작성", "문서 작성", "의사소통")


def build(rows) -> list[dict]:
    duties: dict[str, dict] = {}
    for r in rows:
        d = duties.setdefault(r["세분류코드"], {"name": r["세분류명"], "units": {}, "지식": {}, "기술": {}})
        d["units"][r["능력단위명"]] = None          # dict = 순서를 지키는 중복 제거
        if r["구분"] in ("지식", "기술") and r["내용"].strip():
            d[r["구분"]][r["내용"].strip()] = None
    seen = Counter(item for d in duties.values() for item in {*d["지식"], *d["기술"]})
    limit = max(2, len(duties) * COMMON_RATIO)

    def pick(items) -> list[str]:
        return [i for i in items
                if seen[i] <= limit and not any(w in i for w in GENERIC_WORDS)][:MAX_ITEMS]

    return [{"code": code, "name": d["name"],
             "units": [u for u in d["units"] if not any(w in u for w in GENERIC_WORDS)],
             "knowledge": pick(d["지식"]), "skills": pick(d["기술"])}
            for code, d in sorted(duties.items())]


def main() -> None:
    with open(KSA_PATH, encoding="utf-8-sig", newline="") as f:
        profiles = build(csv.DictReader(f))
    with open(PROFILE_PATH, "w", encoding="utf-8") as f:
        for p in profiles:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")
    print(f"직무 설명 {len(profiles)}개 저장: {PROFILE_PATH}")


if __name__ == "__main__":
    main()
