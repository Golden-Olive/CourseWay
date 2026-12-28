-- 이미 만든 DB에 user_roadmaps 추가 (기존 데이터는 그대로, 여러 번 실행해도 됨)
-- 새로 만드는 DB는 schema.sql에 들어 있어서 필요 없음

SET NAMES utf8mb4;
USE CourseWay_DB;

-- 로드맵 본체(roadmaps)는 직업·트랙 세트마다 1개를 같이 쓰고, 유저별 구분은 이 표로 함
-- roadmaps로 FK를 걸지 않음: 직업을 다시 분석하면 본체가 지워지는데, 유저 기록까지 지워지면 안 됨
CREATE TABLE IF NOT EXISTS user_roadmaps (
    user_id           BIGINT UNSIGNED NOT NULL COMMENT '사용자 ID',
    roadmap_hash      CHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL COMMENT '로드맵 해시 SHA-256(직업 코드|정렬한 트랙 코드), 같은 직업·세트면 유저가 달라도 같음',
    job_id            SMALLINT UNSIGNED NOT NULL COMMENT '직업 ID',
    track_set         VARCHAR(50) NOT NULL COMMENT '트랙 세트·학과 (API의 set 값: V021,V022 / Y050)',
    selected_courses  JSON COMMENT '고른 과목의 학수번호 배열, 고친 적 없으면 NULL (전체 선택)',
    created_at        DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '처음 연 일시',
    last_opened_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '마지막으로 연 일시',
    PRIMARY KEY (user_id, roadmap_hash),
    KEY idx_user_roadmaps_opened (user_id, last_opened_at),
    CONSTRAINT fk_user_roadmaps_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
    CONSTRAINT fk_user_roadmaps_job  FOREIGN KEY (job_id)  REFERENCES jobs (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='사용자별 로드맵 (유저 ↔ 로드맵 해시)';
