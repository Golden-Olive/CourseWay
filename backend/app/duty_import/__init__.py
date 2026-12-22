"""NCS CSV(ncs_clpos_unit.csv, ncs_ksa_ability_attitude.csv)의 세분류를 직무(ncs_duties)로 DB에 적재한다.

로드맵 배치가 만드는 job_duties·duty_courses가 이 표를 가리키므로 배치보다 먼저 실행한다.
실행: backend 폴더에서 `python -m app.duty_import [--dry-run]`
"""
