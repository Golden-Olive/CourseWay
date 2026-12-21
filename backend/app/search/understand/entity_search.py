"""이름 찾기 (코드 + 임베딩): 질문에 나온 말 → DB에 있는 실제 이름(들)

찾는 순서 (앞에서 정해지면 끝, 임베딩은 마지막 단계에서만 씀 → 대부분의 질문은 추가 호출 없음)
  1. 이름이 똑같음                                  → 그 이름 (one)
  2. 별칭이 똑같음 (캡디, OS 등)                    → 그 이름들
  3. 질문의 말이 이름 안에 들어 있음 (캡스톤디자인) → 그 이름들
  4. 이름이 질문의 말 안에 들어 있음               → 가장 긴 이름
  5. 별칭 안에 들어 있음
  6. 글자 비교(오타) + 임베딩(뜻이 비슷한 말)을 순위로 합쳐서 후보를 뽑고 규칙으로 판단
     - 임베딩만으로 확정되는 경우: 과목은 그 과목으로, 직업·트랙·직무는 되묻기 (없는 직업을 비슷한 직업으로 바꿔 답하지 않게)
결과(Match.kind)
  one   : 하나로 확정
  group : 같은 말이 들어간 이름이 여러 개 (group_ok인 종류만, MAX_GROUP개 이하) → 전부 보여 줌
  ask   : 비슷한 후보 여러 개 → 되묻기
  none  : 없음 → 다음 단계(지식그래프·웹). 직업·트랙·직무는 뜻만 비슷한 이름이 names에 참고용으로 들어갈 수 있음
- 기준 점수는 아래 상수 (tests/search_eval 채점 결과를 보고 조정)
"""
import logging
import threading
from collections import OrderedDict
from dataclasses import dataclass
from difflib import SequenceMatcher

import numpy as np

from .embedder import Embedder
from .entity_index import KindIndex
from .resolver import name_key

logger = logging.getLogger(__name__)

SURE_TEXT = 0.75     # 글자가 이 이상 비슷하고
GAP_TEXT = 0.10      # 2등과 이만큼 차이 나면 확정
MAYBE_TEXT = 0.40    # 후보로 보여 줄 최소 글자 비슷한 정도
SURE_EMB = 0.60      # 임베딩 비슷한 정도 (코사인)가 이 이상이고
GAP_EMB = 0.05       # 2등과 이만큼 차이 나면 확정
MAYBE_EMB = 0.40
STRICT_TEXT = 0.85   # 직업·트랙·직무: 글자가 이 이상 거의 같아야 DB의 것으로 확정 (그 아래는 DB에 없는 것으로 보고 지식그래프·웹으로)
DESC_PENALTY = 0.08  # 설명 임베딩은 이름 임베딩보다 낮게 쳐 줌
MAX_GROUP = 24       # 같은 말이 들어간 이름이 이 개수 이하면 묶음으로 전부 보여 줌, 넘으면 되묻기 (캡스톤디자인처럼 학과마다 있는 과목 포함)
MIN_GROUP_KEY = 2    # 묶음으로 찾을 최소 글자 수
MIN_SUP_KEY = 3      # "이름이 질문 안에 들어 있음"으로 찾을 이름의 최소 글자 수
MIN_SUP_RATIO = 0.6  # 그 이름이 질문의 말에서 차지하는 최소 비율
MAX_CHOICES = 3
QUERY_CACHE = 500


@dataclass(frozen=True)
class Match:
    kind: str                          # one, group, ask, none
    names: tuple[str, ...] = ()


NONE = Match("none")


def _bigrams(s: str) -> set[str]:
    return {s[i:i + 2] for i in range(len(s) - 1)} or {s}


def text_score(a: str, b: str) -> float:
    """글자 비슷한 정도 0~1 (오타에 강하게: 순서 비교 + 두 글자 조각 겹침 중 큰 값)"""
    if not a or not b:
        return 0.0
    ba, bb = _bigrams(a), _bigrams(b)
    dice = 2 * len(ba & bb) / (len(ba) + len(bb))
    return max(SequenceMatcher(None, a, b).ratio(), dice)


class EntityResolver:
    def __init__(self, names: list[str], *, group_ok: bool = False, index: KindIndex | None = None,
                 embedder: Embedder | None = None):
        self._names = list(dict.fromkeys(n for n in names if n))
        self._keys = {n: name_key(n) for n in self._names}
        self._by_key: dict[str, list[str]] = {}               # 공백만 다른 이름(소프트웨어공학 / 소프트웨어 공학)은 같은 키
        for n in self._names:
            self._by_key.setdefault(self._keys[n], []).append(n)
        self._group_ok = group_ok
        self._embedder = embedder

        # 별칭: 이름이 실제로 있는 것만
        self._alias_keys: dict[str, list[str]] = {}          # 별칭 키 → 이름들
        self._aliases_of: dict[str, list[str]] = {}          # 이름 → 별칭 키들
        if index:
            valid = set(self._names)
            for name, aliases in index.aliases.items():
                if name not in valid:
                    continue
                for a in aliases:
                    k = name_key(a)
                    if len(k) >= 2:
                        self._alias_keys.setdefault(k, []).append(name)
                        self._aliases_of.setdefault(name, []).append(k)

        # 임베딩: 색인에 있는 이름만 (새로 생긴 이름은 임베딩 점수 없음)
        self._row: dict[str, int] = {}
        self._name_vecs = self._desc_vecs = None
        if index and embedder is not None and index.name_vecs is not None:
            self._row = {n: i for i, n in enumerate(index.names)}
            self._name_vecs, self._desc_vecs = index.name_vecs, index.desc_vecs
        self._query_cache: OrderedDict[str, np.ndarray | None] = OrderedDict()
        self._lock = threading.Lock()

    @property
    def names(self) -> list[str]:
        return list(self._names)

    # ------------------------------------------------------------------
    # 예전 인터페이스 (이름, 후보) — 묶음이 필요 없는 곳(직업·트랙·직무)이 씀
    # ------------------------------------------------------------------
    def resolve(self, text: str | None) -> tuple[str | None, list[str]]:
        m = self.match(text)
        if m.kind == "one":
            return m.names[0], []
        return (None, list(m.names[:MAX_CHOICES])) if m.kind in ("ask", "group") else (None, [])

    # ------------------------------------------------------------------
    def match(self, text: str | None, fuzzy: bool = True) -> Match:
        """fuzzy=False면 이름·별칭이 글자 그대로 들어 있는 경우만 보고, 비슷한 것 찾기(오타·임베딩)는 하지 않음"""
        key = name_key(text or "")
        if not key or not self._names:
            return NONE
        if key in self._by_key:
            return self._one_or_group(self._by_key[key], key)
        if hit := self._alias_keys.get(key):
            return self._one_or_group(hit, key)
        if len(key) >= MIN_GROUP_KEY:
            if sub := [n for n in self._names if key in self._keys[n]]:
                return self._one_or_group(sub, key)
        # 이름이 질문의 말 안에 들어 있음: 질문의 말이 이름보다 훨씬 길면(오타 난 긴 이름) 이 규칙을 쓰지 않음
        if sup := [n for n in self._names if len(self._keys[n]) >= MIN_SUP_KEY and self._keys[n] in key
                   and len(self._keys[n]) >= MIN_SUP_RATIO * len(key)]:
            longest = max(len(self._keys[n]) for n in sup)
            return self._one_or_group([n for n in sup if len(self._keys[n]) == longest], key)
        if len(key) >= MIN_GROUP_KEY:
            if asub := [n for ak, ns in self._alias_keys.items() if key in ak for n in ns]:
                return self._one_or_group(asub, key)
        return self._fuzzy(key, text or "") if fuzzy else NONE

    # ------------------------------------------------------------------
    def _one_or_group(self, names: list[str], key: str) -> Match:
        names = list(dict.fromkeys(names))
        if len(names) == 1:
            return Match("one", (names[0],))
        if len({self._keys[n] for n in names}) == 1:           # 공백·기호만 다른 같은 이름들
            return Match("group" if self._group_ok else "one", tuple(names) if self._group_ok else (names[0],))
        if self._group_ok and len(names) <= MAX_GROUP:
            return Match("group", tuple(names))
        # 묶음으로 보여 주지 않는 종류이거나 너무 많음 → 그 안에서 가장 비슷한 것으로 좁힘
        scores = {n: self._text_score(key, n) for n in names}
        ranked = sorted(scores, key=scores.get, reverse=True)
        if scores[ranked[0]] >= SURE_TEXT and scores[ranked[0]] - scores[ranked[1]] >= GAP_TEXT:
            return Match("one", (ranked[0],))
        return Match("ask", tuple(ranked[:MAX_CHOICES]))

    def _text_score(self, key: str, name: str) -> float:
        return max([text_score(key, self._keys[name]), *(text_score(key, a) for a in self._aliases_of.get(name, []))])

    def _fuzzy(self, key: str, text: str) -> Match:
        tscore = {n: self._text_score(key, n) for n in self._names}
        t_rank = self._by_distinct_key(sorted(tscore, key=tscore.get, reverse=True))
        escore = self._embedding_scores(text)
        e_rank = self._by_distinct_key(sorted(escore, key=escore.get, reverse=True)) if escore else []

        if not self._group_ok:           # 직업·트랙·직무: 점수가 아주 높을 때만 DB, 아니면 DB에 없는 것 (되묻지도, 뜻만 비슷한 걸 고르지도 않음)
            top, second = tscore[t_rank[0]], (tscore[t_rank[1]] if len(t_rank) > 1 else 0.0)
            if top >= STRICT_TEXT and top - second >= GAP_TEXT:
                return Match("one", (t_rank[0],))
            return Match("none", tuple(t_rank[:MAX_CHOICES]))

        sure_t = tscore[t_rank[0]] >= SURE_TEXT and (len(t_rank) == 1 or tscore[t_rank[0]] - tscore[t_rank[1]] >= GAP_TEXT)
        sure_e = bool(e_rank) and escore[e_rank[0]] >= SURE_EMB and (len(e_rank) == 1 or escore[e_rank[0]] - escore[e_rank[1]] >= GAP_EMB)
        if sure_t and sure_e and t_rank[0] != e_rank[0]:
            return Match("ask", (t_rank[0], e_rank[0]))           # 글자와 뜻이 서로 다른 걸 가리킴 → 되묻기
        if sure_t:
            return Match("one", (t_rank[0],))
        if sure_e:
            return Match("one", (e_rank[0],))

        fused: dict[str, float] = {}                              # 순위 합치기 (RRF)
        for ranking in (t_rank[:10], e_rank[:10]):
            for i, n in enumerate(ranking):
                fused[n] = fused.get(n, 0.0) + 1.0 / (60 + i)
        ranked = sorted(fused, key=fused.get, reverse=True)
        cands = [n for n in ranked if tscore[n] >= MAYBE_TEXT or escore.get(n, 0.0) >= MAYBE_EMB][:MAX_CHOICES]
        return Match("ask", tuple(cands)) if cands else Match("none", tuple(ranked[:MAX_CHOICES]))

    def _by_distinct_key(self, ranked: list[str]) -> list[str]:
        """같은 키(공백만 다른 이름)는 하나로 줄임 → 1등과 2등의 차이를 잴 때 같은 이름끼리 비교하지 않게"""
        seen, out = set(), []
        for n in ranked:
            if self._keys[n] not in seen:
                seen.add(self._keys[n])
                out.append(n)
        return out

    # ------------------------------------------------------------------
    # 임베딩 점수 (이름 → 코사인): 임베딩을 못 쓰면 빈 dict
    # ------------------------------------------------------------------
    def _embedding_scores(self, text: str) -> dict[str, float]:
        if self._name_vecs is None:
            return {}
        qv = self._query_vector(text)
        if qv is None:
            return {}
        sims = self._name_vecs @ qv
        if self._desc_vecs is not None:
            sims = np.maximum(sims, self._desc_vecs @ qv - DESC_PENALTY)
        return {n: float(sims[i]) for n, i in self._row.items() if n in self._keys}

    def _query_vector(self, text: str) -> np.ndarray | None:
        with self._lock:
            if text in self._query_cache:
                self._query_cache.move_to_end(text)
                return self._query_cache[text]
        try:
            v = np.asarray(self._embedder.embed([text])[0], dtype=np.float32)
            v = v / (np.linalg.norm(v) or 1.0)
        except Exception as e:                      # 임베딩이 실패해도 글자 비교로 계속
            logger.warning("    [검색] 임베딩 실패 → 글자 비교만 사용 (%s)", e)
            return None
        with self._lock:
            self._query_cache[text] = v
            if len(self._query_cache) > QUERY_CACHE:
                self._query_cache.popitem(last=False)
        return v
