"""로드맵용 비교과 추천 (AI 없음, 저장된 점수로 고르기만)

1. 영역 점수 = 이 직업의 하위능력 점수 중 그 영역 안에서 가장 높은 것
2. 영역을 점수 높은 순으로 TOP_AREAS개 (맞는 프로그램이 하나도 없는 영역은 건너뜀)
3. 영역 안 프로그램 점수 = max(직업의 하위능력 점수 × 프로그램의 그 하위능력 점수)
   - 프로그램 쪽 점수가 MIN_PROGRAM_SCORE 미만인 연결은 안 씀 (조금만 기르는 프로그램이 섞이지 않게)
4. 프로그램 점수 높은 순 → 포인트 높은 순 → 번호 순으로 PER_AREA개
- 한 프로그램이 여러 영역에 나올 수 있음 (화면 예시처럼)
"""
from .models import AbilityPick, Competency, CompetencyScore, Program

TOP_AREAS = 3
PER_AREA = 15
MIN_PROGRAM_SCORE = 0.4


def pick_programs(
    job_scores: list[CompetencyScore],
    competencies: list[Competency],
    program_scores: dict[int, dict[str, float]],
    programs: list[Program],
    top_areas: int = TOP_AREAS,
    per_area: int = PER_AREA,
    min_program_score: float = MIN_PROGRAM_SCORE,
) -> list[AbilityPick]:
    by_code = {c.code: c for c in competencies}
    job = {s.code: s for s in job_scores if s.code in by_code and s.score > 0}
    by_id = {p.id: p for p in programs}

    areas: dict[str, AbilityPick] = {}
    for code, s in job.items():
        c = by_code[code]
        pick = areas.get(c.area_code)
        if pick is None or s.score > pick.score:
            areas[c.area_code] = AbilityPick(c.area_code, c.area_name, s.score, s.reason, c.name)

    out: list[AbilityPick] = []
    for pick in sorted(areas.values(), key=lambda a: (-a.score, a.area_code)):
        codes = [code for code in job if by_code[code].area_code == pick.area_code]
        ranked = []
        for pid, scores in program_scores.items():
            program = by_id.get(pid)
            if program is None:
                continue
            best = max((job[code].score * scores[code] for code in codes
                        if scores.get(code, 0.0) >= min_program_score), default=0.0)
            if best > 0:
                ranked.append((program, round(best, 4)))
        if not ranked:
            continue
        ranked.sort(key=lambda x: (-x[1], -x[0].point, x[0].id))
        pick.programs = ranked[:per_area]
        out.append(pick)
        if len(out) == top_areas:
            break
    return out
