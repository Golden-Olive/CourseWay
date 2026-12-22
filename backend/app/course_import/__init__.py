"""과목 파일(input/courses.json)을 읽어 courses → course_tracks → course_sections 순서로 DB에 적재한다.

트랙(tracks.code)을 가리키므로 app.track_import를 먼저 실행해야 한다.
실행: backend 폴더에서 `python -m app.course_import [--dry-run] [--json 경로]`
"""
