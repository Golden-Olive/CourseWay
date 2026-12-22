"""NCS 직무 공통 능력(직업기초능력) CSV를 읽어 영역(ncs_competency_areas) → 하위능력(ncs_competencies)
→ 요소(ncs_competency_elements) 순서로 DB에 적재한다.

실행: backend 폴더에서 `python -m app.competency_import [--dry-run] [--csv 경로]`
"""
