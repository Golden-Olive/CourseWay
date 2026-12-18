"""이름 맞추기 (코드, LLM 없음): 질문에 나온 이름 → DB에 있는 실제 이름

순서: 정확히 같음 → 한쪽이 다른 쪽을 포함 → 글자 비슷한 정도
- 확정이 안 되면 후보를 최대 3개 돌려줌 (화면에서 "혹시 이건가요?"로 물어봄)
"""
import re
from difflib import SequenceMatcher

SURE = 0.75      # 이 이상 비슷하고
GAP = 0.1        # 2등과 이만큼 차이 나면 확정
MAYBE = 0.4      # 후보로 보여 줄 최소 비슷한 정도


def name_key(name: str) -> str:
    """비교용 이름 (공백, 기호 빼고 소문자)"""
    return re.sub(r"[\s·・\-_/()\[\]]", "", name or "").lower()


class NameResolver:
    def __init__(self, names: list[str]):
        self._names = list(dict.fromkeys(n for n in names if n))
        self._keys = {n: name_key(n) for n in self._names}

    @property
    def names(self) -> list[str]:
        return list(self._names)

    def resolve(self, text: str | None) -> tuple[str | None, list[str]]:
        """(확정 이름, 후보 목록) — 확정이면 후보는 빈 목록"""
        if not text:
            return None, []
        key = name_key(text)
        if not key:
            return None, []
        for n in self._names:
            if self._keys[n] == key:
                return n, []
        contains = [n for n in self._names if key in self._keys[n] or self._keys[n] in key]
        if len(contains) == 1:
            return contains[0], []
        pool = contains or self._names
        scored = sorted(((SequenceMatcher(None, key, self._keys[n]).ratio(), n) for n in pool), reverse=True)
        if scored and scored[0][0] >= SURE and (len(scored) == 1 or scored[0][0] - scored[1][0] >= GAP):
            return scored[0][1], []
        return None, [n for s, n in scored[:3] if s >= MAYBE or contains]
