"""그래프에 과목 후보가 없는 직무를 직무 설명 + 강의계획서로 보충

1. input/duty_profiles.jsonl의 직무 설명과 비슷한 과목 10개 찾기 (임베딩)
2. AI가 그 10개 안에서만 고름. 강의계획서 문장을 그대로 인용하지 못하면 버림
3. 채택한 과목은 기여도 EXTRA_WEIGHT로 돌려줌 (그래프 기여도가 없으므로 고정값)

* 판정 결과는 output/duty_extra/matches.jsonl에 남기고, 같은 직무는 다시 호출하지 않음
* 임베딩은 output/work/embeddings/duty_extra.json에 캐시
"""
import hashlib
import json
import logging
import math
import re
import threading

from openai import OpenAI

from app.helpers.config import BACKEND_DIR, WORK_DIR
from app.helpers.env import get_api_key, get_embed_model
from app.domain.models import DutyCourseLink
from app.repositories.track_catalog import same_course_key

from .duty_profile import GENERIC_WORDS, PROFILE_PATH

logger = logging.getLogger(__name__)

COURSES_PATH = BACKEND_DIR / "input" / "courses.json"
MATCHES_PATH = BACKEND_DIR / "output" / "duty_extra" / "matches.jsonl"
CACHE_PATH = WORK_DIR / "embeddings" / "duty_extra.json"

TOP_CANDIDATES = 10
MAX_PICKS = 5
MIN_RELEVANCE = 0.7       # 그래프 쪽 기준(0.3)보다 훨씬 엄격하게 (억지 연결 방지)
RULE_VERSION = 2          # 판정 기준을 바꾸면 올림 → 예전 판정은 쓰지 않고 다시 판정
# 어느 직무에나 붙는 범용 과목 (이름에 포함되면 후보에서 뺌)
GENERIC_COURSES = ("산학협력", "지역사회", "인턴", "진로", "포트폴리오", "세미나", "자기개발", "인류 문제해결")
MIN_QUOTE = 6             # 인용 문장 최소 글자 수 (공백 제외)
EXTRA_WEIGHT = 0.2        # 보충 과목의 기여도 (그래프 연결의 중간값과 비슷한 수준)
COURSE_CHARS = 2500       # 임베딩에 넣는 과목 글 길이
PROMPT_CHARS = 1200       # AI에게 보여 주는 과목 글 길이
PROFILE_CHARS = 3000

PROMPT = (
    'NCS 직무 "{name}"에 실제로 도움이 되는 대학 과목만 골라.\n'
    "직무 설명:\n{profile}\n\n"
    "과목 후보 (번호, 과목명, 강의계획서):\n{courses}\n\n"
    "규칙\n"
    "- 후보에 있는 과목만, 최대 {max_picks}개\n"
    "- quote에는 그 과목 강의계획서에 있는 문장 일부를 글자 그대로 옮길 것 (직무와 이어지는 부분)\n"
    "- 이 직무의 핵심 전문 내용(그 분야의 지식·기술)을 직접 가르치는 과목만 고를 것\n"
    "- 일정·원가·품질·프로젝트 관리, 통계, 의사소통, 문제해결처럼 어느 직무에나 쓰는 역량만 겹치면 제외\n"
    "  (직무 자체가 그 일을 전문으로 하는 경우는 예외)\n"
    "- relevance는 0~1. 단어만 같거나 분야가 다르면 고르지 말 것\n"
    "- 억지로 채우지 말 것. 맞는 과목이 없으면 빈 목록\n"
    '형식: {{"picks": [{{"idx": 1, "quote": "...", "relevance": 0.0}}]}}'
)


class OpenAIEmbed:
    def __init__(self, model: str | None = None):
        self.model = model or get_embed_model() or "text-embedding-3-small"
        self._client = None

    def embed(self, texts: list[str]) -> list[list[float]]:
        if self._client is None:
            self._client = OpenAI(api_key=get_api_key())
        out: list[list[float]] = []
        for i in range(0, len(texts), 100):
            res = self._client.embeddings.create(model=self.model, input=texts[i:i + 100])
            out.extend(d.embedding for d in sorted(res.data, key=lambda d: d.index))
        return out


def _squash(text: str) -> str:
    return re.sub(r"\s+", "", text)


def course_text(course: dict) -> str:
    """과목명 + 가장 최근 강의계획서의 개요, 목표, 학습성과, 주차 주제"""
    plans = course.get("plans") or {}
    plan = plans[max(plans)] if plans else {}
    parts = [course.get("kwamokname", ""), plan.get("overview") or "", plan.get("goal") or ""]
    parts += [o for o in plan.get("outcomes") or [] if isinstance(o, str)]
    parts += [w.get("topic") or "" for w in plan.get("weeks") or [] if isinstance(w, dict)]
    return " ".join(" ".join(p.split()) for p in parts if p)[:COURSE_CHARS]


def profile_text(profile: dict) -> str:
    return (f"직무: {profile['name']}\n능력단위: {', '.join(profile['units'])}\n"
            f"지식: {', '.join(profile['knowledge'])}\n기술: {', '.join(profile['skills'])}")[:PROFILE_CHARS]


class CourseSupplementer:
    def __init__(self, llm, embedder=None, profile_path=PROFILE_PATH, courses_path=COURSES_PATH,
                 matches_path=MATCHES_PATH, cache_path=CACHE_PATH):
        self._llm = llm
        self._embedder = embedder or OpenAIEmbed()
        self._profile_path = profile_path
        self._courses_path = courses_path
        self._matches_path = matches_path
        self._cache_path = cache_path
        self._lock = threading.Lock()
        self._profiles = None
        self._courses = None        # [(과목 코드, 과목명, 글)]
        self._vectors = None

    # ------------------------------------------------------------------
    # 직무 1개 → 연결 레코드 (직무 설명이 없으면 빈 목록, AI 호출 없음)
    # ------------------------------------------------------------------
    def links(self, duty_id: str, duty_name: str) -> list[DutyCourseLink]:
        with self._lock:
            picks = self._saved(duty_id)
            if picks is None:
                profile = self._load_profiles().get(duty_id)
                if profile is None:
                    logger.info("    [%s] 직무 설명이 없어서 보충 안 함", duty_name)
                    return []
                picks = self._select(profile)
                self._save(duty_id, duty_name, picks)
        for p in picks:
            logger.info("    [%s] 보충 채택: %s (관련도 %.2f) \"%s\"", duty_name, p["name"], p["relevance"], p["quote"][:60])
        if not picks:
            logger.info("    [%s] 보충: 맞는 과목 없음", duty_name)
        return [DutyCourseLink(duty_id=duty_id, course_id=p["code"], weight=EXTRA_WEIGHT,
                               source="extra", status="candidate") for p in picks]

    def _select(self, profile: dict) -> list[dict]:
        candidates = self._candidates(profile)
        listing = "\n".join(f"{i}. {name}: {text[:PROMPT_CHARS]}" for i, (_, name, text) in enumerate(candidates, 1))
        result = self._llm.chat_json(PROMPT.format(
            name=profile["name"], profile=profile_text(profile), courses=listing, max_picks=MAX_PICKS))
        if not isinstance(result.get("picks"), list):
            raise ValueError("AI 응답에 picks가 없음")   # 저장하지 않음 → 다음에 다시 시도
        picks: dict[str, dict] = {}
        for item in result["picks"]:
            pick = self._validate(candidates, item)
            if pick and pick["code"] not in picks:
                picks[pick["code"]] = pick
        return list(picks.values())[:MAX_PICKS]

    @staticmethod
    def _validate(candidates, item) -> dict | None:
        try:
            idx, relevance = int(item["idx"]), float(item["relevance"])
            quote = str(item["quote"]).strip()
        except (KeyError, TypeError, ValueError):
            return None
        if not 1 <= idx <= len(candidates) or not MIN_RELEVANCE <= relevance <= 1:
            return None
        code, name, text = candidates[idx - 1]
        squashed = _squash(quote)
        # AI에게 보여 준 부분에 실제로 있는 문장만 인정 (과목명만 옮긴 것은 근거가 아님)
        if len(squashed) < MIN_QUOTE or squashed == _squash(name) or squashed not in _squash(text[:PROMPT_CHARS]):
            return None
        if any(w in quote for w in GENERIC_WORDS):      # "프로젝트 일정관리" 같은 공통 항목은 근거가 아님
            return None
        return {"code": code, "name": name, "relevance": relevance, "quote": quote}

    # ------------------------------------------------------------------
    # 비슷한 과목 찾기 (이름이 같은 과목은 하나만)
    # ------------------------------------------------------------------
    def _candidates(self, profile: dict) -> list[tuple[str, str, str]]:
        if self._courses is None:
            data = json.loads(self._courses_path.read_text(encoding="utf-8"))
            self._courses = [(c["kwamokcode"], c["kwamokname"], course_text(c)) for c in data]
            self._vectors = self._embed([text for _, _, text in self._courses])
        query = self._embed([profile_text(profile)])[0]

        def cosine(v):
            norm = math.sqrt(sum(a * a for a in v) * sum(b * b for b in query)) or 1.0
            return sum(a * b for a, b in zip(v, query)) / norm

        ranked = sorted(zip(self._courses, self._vectors), key=lambda cv: -cosine(cv[1]))
        found, names = [], set()
        for course, _ in ranked:
            key = same_course_key(course[1])
            if key not in names and not any(w in course[1] for w in GENERIC_COURSES):
                names.add(key)
                found.append(course)
            if len(found) == TOP_CANDIDATES:
                break
        return found

    def _embed(self, texts: list[str]) -> list[list[float]]:
        cache = json.loads(self._cache_path.read_text(encoding="utf-8")) if self._cache_path.exists() else {}
        model = getattr(self._embedder, "model", "")
        keys = [hashlib.sha1(f"{model}\n{t}".encode()).hexdigest() for t in texts]
        missing = {k: t for k, t in zip(keys, texts) if k not in cache}
        if missing:
            cache.update(zip(missing, self._embedder.embed(list(missing.values()))))
            self._cache_path.parent.mkdir(parents=True, exist_ok=True)
            self._cache_path.write_text(json.dumps(cache), encoding="utf-8")
        return [cache[k] for k in keys]

    # ------------------------------------------------------------------
    # 직무 설명, 판정 결과 파일
    # ------------------------------------------------------------------
    def _load_profiles(self) -> dict[str, dict]:
        if self._profiles is None:
            lines = self._profile_path.read_text(encoding="utf-8").splitlines()
            self._profiles = {p["code"]: p for p in map(json.loads, filter(None, lines))}
        return self._profiles

    def _saved(self, duty_id: str) -> list[dict] | None:
        if not self._matches_path.exists():
            return None
        found = None
        for line in self._matches_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                if row["duty"] == duty_id and row.get("rule") == RULE_VERSION:
                    found = row["picks"]
        return found

    def _save(self, duty_id: str, duty_name: str, picks: list[dict]) -> None:
        self._matches_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self._matches_path, "a", encoding="utf-8") as f:
            f.write(json.dumps({"rule": RULE_VERSION, "duty": duty_id, "name": duty_name, "picks": picks}, ensure_ascii=False) + "\n")


def load_supplementer(llm) -> CourseSupplementer | None:
    """직무 설명 파일이 없으면 None (보충 없이 예전처럼 동작)"""
    return CourseSupplementer(llm) if PROFILE_PATH.exists() else None
