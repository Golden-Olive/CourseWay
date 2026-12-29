"""로드맵 학기 배치 (DB에 저장하기 전에 과목을 학기에 나눠 넣음)

규칙
* 넣을 수 있는 학기 (can_take)
  - 고정 과목(fixed, 영어커뮤니케이션): 정해진 학기에서 안 움직임
  - 교양필수(flexible): 아무 학기
  - 1학기에만 열리는 과목(term 1): 1-1, 2-1, 3-1, 4-1 / 2학기에만(term 2): 1-2, 2-2, 3-2, 4-2
  - 두 학기 다 열리면: 교육과정 학기와 같은 1학기끼리·2학기끼리 (학년도 없으면 아무 학기)
1. 학년이 있는 과목은 교육과정 학기에 먼저 넣음
   - 선수 과목이 같은 학기나 뒤 학기에 있으면, 선수 과목을 앞 학기로 당김 (가장 가까운, 넣을 수 있는 학기)
   - 선수 과목을 앞으로 못 당기면 (그 학기에만 열림 등) 이 과목을 선수 과목 뒤 가장 가까운 학기로 미룸
2. 한 학기가 최대 학점을 넘으면, 넘는 학기에서 과목을 옮김 (기본 999 = 제한 없음 → 옮기지 않음)
   - 필수가 아닌 과목부터, 기여도(weight)가 낮은 과목부터 옮김 (고정 과목은 안 옮김)
   - 그래도 넘으면 필수 과목(전필, 전기, 교필)도 옮김 (로드맵에서 빼지는 않음)
   - 넣을 수 있는 학기 중 넣어도 최대 학점을 안 넘는 곳,
     그중 가장 가까운 학기로 (같으면 학점이 적은 학기)
   - 선수 과목 순서를 지킴 (선수 과목보다 앞, 이 과목을 선수로 둔 과목보다 뒤로는 안 옮김)
   - 옮길 곳이 없으면 그대로 두고 경고
3. 학년이 없는 과목은 넣을 수 있고 최대 학점을 안 넘는 학기 중 학점이 가장 적은 학기에 넣음
   (과목의 prefer 학기 범위 안에서 먼저 찾고, 없으면 전체에서, 같으면 앞 학기)
   그런 학기가 없으면 학점이 가장 적은 학기에 넣고 경고
* 학점을 모르는 과목(None)은 0학점으로 계산
"""
import logging

from app.domain.models import RoadmapCourse

logger = logging.getLogger(__name__)

SEMESTER_NOS = range(1, 9)                       # 1 = 1-1, 2 = 1-2 ... 8 = 4-2
SEMESTER_NAMES = ["1-1", "1-2", "2-1", "2-2", "3-1", "3-2", "4-1", "4-2"]


def _credit(c: RoadmapCourse) -> int:
    return c.credit or 0


def _name(no: int) -> str:
    return SEMESTER_NAMES[no - 1]


def can_take(c: RoadmapCourse, no: int) -> bool:
    """이 과목을 no 학기(1~8)에 넣을 수 있는지 (홀수 = 1학기, 짝수 = 2학기)"""
    if c.fixed:
        return no == c.semester_no
    if c.flexible:
        return True
    if c.term in (1, 2):
        return no % 2 == c.term % 2
    if c.semester_no:
        return no % 2 == c.semester_no % 2
    return True


class RoadmapPlanner:
    def __init__(self, max_credits: int = 999):          # 999 = 학기 학점 제한 없음
        self._max = max_credits

    # ------------------------------------------------------------------
    # 과목 목록 → {과목 id: semester_no}
    # ------------------------------------------------------------------
    def plan(self, courses: list[RoadmapCourse], prereqs: dict[str, set[str]] | None = None) -> dict[str, int]:
        placed: dict[str, int] = {}
        load = {no: 0 for no in SEMESTER_NOS}
        by_id = {c.course_id: c for c in courses}
        prereqs = prereqs or {}
        dependents: dict[str, set[str]] = {}
        for course, pres in prereqs.items():
            for p in pres:
                dependents.setdefault(p, set()).add(course)

        def keeps_order(course: str, t: int) -> bool:
            """t 학기에 넣어도 선수 과목 순서가 안 깨지는지"""
            if any(p in placed and placed[p] >= t for p in prereqs.get(course, ())):
                return False
            return not any(d in placed and placed[d] <= t for d in dependents.get(course, ()))

        # 1. 학년 있는 과목: 교육과정 학기 그대로
        for c in courses:
            if c.semester_no in load:
                placed[c.course_id] = c.semester_no
                load[c.semester_no] += _credit(c)

        # 1-2. 선수 과목이 뒤에 있으면 앞으로 당기기
        for course, pres in prereqs.items():
            for p in pres:
                if course in placed and p in placed and placed[p] >= placed[course]:
                    targets = [
                        t for t in SEMESTER_NOS
                        if t < placed[course] and load[t] + _credit(by_id[p]) <= self._max and keeps_order(p, t)
                        and can_take(by_id[p], t)
                    ]
                    if not targets:
                        # 선수 과목을 앞으로 못 옮기면 (그 학기에만 열림 등) 이 과목을 뒤로 미룸
                        later = [
                            t for t in SEMESTER_NOS
                            if t > placed[p] and load[t] + _credit(by_id[course]) <= self._max
                            and keeps_order(course, t) and can_take(by_id[course], t)
                        ]
                        if by_id[course].fixed or not later:
                            logger.warning("    [학기 배치] %s의 선수 %s를 앞 학기로 못 옮김", course, p)
                            continue
                        target = min(later)
                        load[placed[course]] -= _credit(by_id[course])
                        load[target] += _credit(by_id[course])
                        logger.info("    [학기 배치] %s: %s → %s (선수 %s가 그 학기에만 열려서 뒤로)",
                                    course, _name(placed[course]), _name(target), p)
                        placed[course] = target
                        continue
                    target = max(targets)
                    load[placed[p]] -= _credit(by_id[p])
                    load[target] += _credit(by_id[p])
                    logger.info("    [학기 배치] %s: %s → %s (선수 과목이라 앞으로)", p, _name(placed[p]), _name(target))
                    placed[p] = target

        # 2. 최대 학점을 넘는 학기 정리
        for no in SEMESTER_NOS:
            if load[no] <= self._max:
                continue
            movable = sorted(
                (by_id[cid] for cid, s in placed.items() if s == no and not by_id[cid].fixed),
                key=lambda c: (c.required, c.weight, -_credit(c)),
            )
            for c in movable:
                if load[no] <= self._max:
                    break
                targets = [
                    t for t in SEMESTER_NOS
                    if t != no and can_take(c, t) and load[t] + _credit(c) <= self._max
                    and keeps_order(c.course_id, t)
                ]
                if not targets:
                    continue
                target = min(targets, key=lambda t: (abs(t - no), load[t]))
                placed[c.course_id] = target
                load[no] -= _credit(c)
                load[target] += _credit(c)
                logger.info("    [학기 배치] %s: %s → %s (최대 %d학점 넘어서 옮김)", c.course_id, _name(no), _name(target), self._max)
            if load[no] > self._max:
                logger.warning("    [학기 배치] %s가 %d학점 (최대 %d), 더 옮길 수 있는 과목 없음", _name(no), load[no], self._max)

        # 3. 학년 없는 과목: 학점이 가장 적은 학기
        for c in sorted((c for c in courses if c.course_id not in placed), key=lambda c: -c.weight):
            fits = [t for t in SEMESTER_NOS
                    if can_take(c, t) and load[t] + _credit(c) <= self._max and keeps_order(c.course_id, t)]
            low, high = c.prefer
            fits = [t for t in fits if low <= t <= high] or fits
            if fits:
                target = min(fits, key=lambda t: (load[t], t))
            else:
                target = min((t for t in SEMESTER_NOS if can_take(c, t)), key=lambda t: (load[t], t))
                logger.warning("    [학기 배치] %s: 선수 순서를 지키면서 넣을 학기가 없어서 %s에 넣음", c.course_id, _name(target))
            placed[c.course_id] = target
            load[target] += _credit(c)
            logger.info("    [학기 배치] %s: 학년 없음 → %s", c.course_id, _name(target))

        logger.info("    [학기 배치] 학기별 학점: %s", ", ".join(f"{_name(n)} {load[n]}" for n in SEMESTER_NOS))
        return placed
