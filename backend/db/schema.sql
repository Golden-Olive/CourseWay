-- CourseWay DB (MySQL 8.0.16+)
-- 시간은 UTC로 저장

SET NAMES utf8mb4;

-- 주의: 실행할 때마다 기존 DB와 모든 데이터를 지우고 새로 만듬
DROP DATABASE IF EXISTS CourseWay_DB;

CREATE DATABASE CourseWay_DB
    DEFAULT CHARACTER SET utf8mb4
    DEFAULT COLLATE utf8mb4_0900_ai_ci;
USE CourseWay_DB;

-- 학사

CREATE TABLE departments (
    id    SMALLINT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '학과 ID',
    name  VARCHAR(50) NOT NULL COMMENT '학과명',
    UNIQUE KEY uq_departments_name (name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='학과';

CREATE TABLE tracks (
    id             SMALLINT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '트랙 ID',
    department_id  SMALLINT UNSIGNED NOT NULL COMMENT '학과 ID',
    code           VARCHAR(10) COMMENT '트랙 코드 (courses.json major_code, hansung_depts_tracks.csv track_code: V021), base_data의 임시학과 행은 NULL',
    name           VARCHAR(50) NOT NULL COMMENT '트랙명',
    kind           VARCHAR(10) NOT NULL DEFAULT '기타' COMMENT '트랙 / 학과 / 기타 (추천은 트랙 2개 또는 학과 1개)'
                   CHECK (kind IN ('트랙', '학과', '기타')),
    UNIQUE KEY uq_tracks_code (code),
    UNIQUE KEY uq_tracks_dept_name (department_id, name),
    CONSTRAINT fk_tracks_dept FOREIGN KEY (department_id) REFERENCES departments (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='트랙';

CREATE TABLE courses (
    id             INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '과목 ID',
    code           VARCHAR(20) NOT NULL COMMENT '학수번호 (그래프 course_code)',
    name           VARCHAR(100) NOT NULL COMMENT '과목명',
    credits        TINYINT UNSIGNED COMMENT '학점, 모르면 NULL' CHECK (credits <= 9),
    department_id  SMALLINT UNSIGNED COMMENT '개설 학과 ID, 교양은 NULL',
    description    TEXT COMMENT '과목 설명',
    UNIQUE KEY uq_courses_code (code),
    KEY idx_courses_name (name),
    CONSTRAINT fk_courses_dept FOREIGN KEY (department_id) REFERENCES departments (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='과목';

CREATE TABLE curriculum_courses (
    department_id    SMALLINT UNSIGNED NOT NULL COMMENT '학과 ID',
    curriculum_year  SMALLINT UNSIGNED NOT NULL COMMENT '적용 입학연도',
    course_id        INT UNSIGNED NOT NULL COMMENT '과목 ID',
    semester_no      TINYINT UNSIGNED NOT NULL COMMENT '권장 학기 (1=1-1, 8=4-2)' CHECK (semester_no BETWEEN 1 AND 8),
    PRIMARY KEY (department_id, curriculum_year, course_id),
    KEY idx_curriculum_semester (department_id, curriculum_year, semester_no),
    CONSTRAINT fk_curriculum_dept   FOREIGN KEY (department_id) REFERENCES departments (id),
    CONSTRAINT fk_curriculum_course FOREIGN KEY (course_id)     REFERENCES courses (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='교육과정';

CREATE TABLE course_tracks (
    course_id  INT UNSIGNED NOT NULL COMMENT '과목 ID',
    track_id   SMALLINT UNSIGNED NOT NULL COMMENT '트랙 ID',
    category   VARCHAR(10) NOT NULL COMMENT '이수구분 (트랙마다 다름)'
               CHECK (category IN ('전공필수', '전공선택', '교양필수', '교양선택', '일반선택')),
    PRIMARY KEY (course_id, track_id),
    CONSTRAINT fk_course_tracks_course FOREIGN KEY (course_id) REFERENCES courses (id) ON DELETE CASCADE,
    CONSTRAINT fk_course_tracks_track  FOREIGN KEY (track_id)  REFERENCES tracks (id)  ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='과목별 트랙';

CREATE TABLE course_prerequisites (
    course_id         INT UNSIGNED NOT NULL COMMENT '과목 ID',
    prereq_course_id  INT UNSIGNED NOT NULL COMMENT '먼저 들어야 하는 과목 ID',
    PRIMARY KEY (course_id, prereq_course_id),
    CONSTRAINT fk_prereq_course FOREIGN KEY (course_id)        REFERENCES courses (id) ON DELETE CASCADE,
    CONSTRAINT fk_prereq_prereq FOREIGN KEY (prereq_course_id) REFERENCES courses (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='선수과목';

CREATE TABLE course_sections (
    id                  INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '분반 ID',
    course_id           INT UNSIGNED NOT NULL COMMENT '과목 ID',
    plan_key            CHAR(19) NOT NULL COMMENT '강의계획서 키 (courses.json plans의 키)',
    semester            CHAR(5) NOT NULL COMMENT '개설 학기 (20261 = 2026년 1학기)',
    section             VARCHAR(5) NOT NULL COMMENT '분반',
    name                VARCHAR(100) NOT NULL COMMENT '계획서상 과목명',
    credit_type         VARCHAR(20) COMMENT '학점·이수구분 원문 (3학점_전공선택)',
    target_year         TINYINT UNSIGNED COMMENT '대상 학년, 전학년이거나 모르면 NULL' CHECK (target_year BETWEEN 1 AND 6),
    time_room           VARCHAR(100) COMMENT '수업 시간·강의실',
    professor           VARCHAR(50) COMMENT '담당 교수',
    department          VARCHAR(50) COMMENT '개설 학과',
    overview            TEXT COMMENT '과목 개요',
    goal                TEXT COMMENT '수업 목표',
    prerequisite        TEXT COMMENT '선수 지식',
    textbook            TEXT COMMENT '주교재',
    reference           TEXT COMMENT '참고문헌',
    grade_attendance    TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '출석 비율(%)' CHECK (grade_attendance <= 100),
    grade_midterm       TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '중간고사 비율(%)' CHECK (grade_midterm <= 100),
    grade_final         TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '기말고사 비율(%)' CHECK (grade_final <= 100),
    grade_assignment    TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '과제 비율(%)' CHECK (grade_assignment <= 100),
    grade_presentation  TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '발표 비율(%)' CHECK (grade_presentation <= 100),
    grade_attitude      TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '태도 비율(%)' CHECK (grade_attitude <= 100),
    uses_ai             BOOLEAN NOT NULL DEFAULT FALSE COMMENT 'AI 활용 수업',
    pbl                 BOOLEAN NOT NULL DEFAULT FALSE COMMENT 'PBL 수업',
    english_class       BOOLEAN NOT NULL DEFAULT FALSE COMMENT '영어 강의',
    capstone            BOOLEAN NOT NULL DEFAULT FALSE COMMENT '캡스톤디자인',
    outcomes            JSON NOT NULL COMMENT '학습성과 문자열 배열',
    weeks               JSON NOT NULL COMMENT '주차별 계획 배열 [{week, topic, t, pt, p, d, ai, pbl}], t·pt·p·d는 원본 플래그 (빈값은 null)',
    UNIQUE KEY uq_course_sections_plan_key (plan_key),
    UNIQUE KEY uq_course_sections_section (course_id, semester, section),
    KEY idx_course_sections_professor (professor),
    CONSTRAINT fk_course_sections_course FOREIGN KEY (course_id) REFERENCES courses (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='분반별 강의계획서';

-- 직업·직무

CREATE TABLE job_fields (
    id           SMALLINT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '분야 ID',
    slug         VARCHAR(30) NOT NULL COMMENT '프론트용 키 (dev, data)',
    name         VARCHAR(50) NOT NULL COMMENT '분야명',
    description  VARCHAR(200) COMMENT '분야 설명',
    sort_order   SMALLINT NOT NULL DEFAULT 0 COMMENT '표시 순서',
    UNIQUE KEY uq_job_fields_slug (slug)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='직업 분야';

CREATE TABLE jobs (
    id           SMALLINT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '직업 ID',
    code         VARCHAR(20) NOT NULL COMMENT '직업코드 (그래프 job_id)',
    field_id     SMALLINT UNSIGNED COMMENT '분야 ID, 없으면 NULL',
    slug         VARCHAR(30) COMMENT '프론트용 키 (backend), 없으면 NULL',
    name         VARCHAR(50) NOT NULL COMMENT '직업명',
    description  VARCHAR(200) COMMENT '직업 설명',
    sort_order   SMALLINT NOT NULL DEFAULT 0 COMMENT '표시 순서',
    UNIQUE KEY uq_jobs_code (code),
    UNIQUE KEY uq_jobs_slug (slug),
    CONSTRAINT fk_jobs_field FOREIGN KEY (field_id) REFERENCES job_fields (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='직업';

CREATE TABLE job_track_matches (
    id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '추천 ID',
    job_id        SMALLINT UNSIGNED NOT NULL COMMENT '직업 ID',
    track1_id     SMALLINT UNSIGNED NOT NULL COMMENT '트랙 2개면 작은 쪽 트랙 ID (제1트랙이라는 뜻 아님), 학과 1개면 학과 (tracks.kind = 학과)',
    track2_id     SMALLINT UNSIGNED COMMENT '트랙 2개면 큰 쪽 트랙 ID, 학과 1개면 NULL',
    track2_key    SMALLINT UNSIGNED AS (IFNULL(track2_id, 0)) VIRTUAL COMMENT '중복 방지용 (학과 1개는 0)',
    track_score   DECIMAL(5,4) COMMENT '직업 선택 → 이 트랙 세트·학과의 정확도 (0~1)' CHECK (track_score BETWEEN 0 AND 1),
    job_score     DECIMAL(5,4) COMMENT '트랙 세트·학과 선택 → 이 직업의 정확도 (0~1)' CHECK (job_score BETWEEN 0 AND 1),
    track_reason  TEXT COMMENT '직업 선택 → 이 트랙 세트·학과를 추천한 이유',
    job_reason    TEXT COMMENT '트랙 세트·학과 선택 → 이 직업을 추천한 이유',
    evidence      JSON NOT NULL COMMENT '근거 {courses: [{code, name, tracks, duty, weight}], missing_courses: [과목명]}',
    job_rank      SMALLINT UNSIGNED COMMENT '이 직업에서 추천 순위 (1부터, 개수 제한 없음), 순위 밖은 NULL' CHECK (job_rank >= 1),
    track_rank    SMALLINT UNSIGNED COMMENT '이 트랙 세트·학과에서 직업 순위 (1부터), 순위 밖은 NULL' CHECK (track_rank >= 1),
    updated_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '계산일시',
    UNIQUE KEY uq_job_track_matches_set (job_id, track1_id, track2_key),
    UNIQUE KEY uq_job_track_matches_job_rank (job_id, job_rank),
    UNIQUE KEY uq_job_track_matches_track_rank (track1_id, track2_key, track_rank),
    CONSTRAINT chk_job_track_matches_order CHECK (track1_id < track2_id),
    CONSTRAINT chk_job_track_matches_rank  CHECK (job_rank IS NOT NULL OR track_rank IS NOT NULL),
    CONSTRAINT chk_job_track_matches_score CHECK ((job_rank IS NULL OR track_score IS NOT NULL) AND (track_rank IS NULL OR job_score IS NOT NULL)),
    CONSTRAINT fk_job_track_matches_job    FOREIGN KEY (job_id)    REFERENCES jobs (id)   ON DELETE CASCADE,
    CONSTRAINT fk_job_track_matches_track1 FOREIGN KEY (track1_id) REFERENCES tracks (id) ON DELETE CASCADE,
    CONSTRAINT fk_job_track_matches_track2 FOREIGN KEY (track2_id) REFERENCES tracks (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='직업 ↔ 트랙 세트·학과 추천';

CREATE TABLE ncs_duties (
    id           INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '직무 ID',
    code         VARCHAR(10) COMMENT 'NCS 세분류 코드',
    name         VARCHAR(100) NOT NULL COMMENT 'NCS 세분류명',
    major_name   VARCHAR(50) COMMENT '대분류명',
    middle_name  VARCHAR(50) COMMENT '중분류명',
    minor_name   VARCHAR(50) COMMENT '소분류명',
    description  TEXT COMMENT '직무 설명',
    UNIQUE KEY uq_ncs_duties_code (code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='직무 (NCS 세분류)';

CREATE TABLE ncs_segments (
    id           SMALLINT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '세분류 ID',
    code         VARCHAR(10) NOT NULL COMMENT 'NCS 세분류 코드',
    name         VARCHAR(100) NOT NULL COMMENT 'NCS 세분류명',
    major_name   VARCHAR(50) COMMENT '대분류명',
    middle_name  VARCHAR(50) COMMENT '중분류명',
    minor_name   VARCHAR(50) COMMENT '소분류명',
    UNIQUE KEY uq_ncs_segments_code (code),
    FULLTEXT KEY ft_ncs_segments_name (name, major_name, middle_name, minor_name) WITH PARSER ngram
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='NCS 세분류 전체 (검색용, ncs_duties와 별개)';

CREATE TABLE job_duties (
    job_id           SMALLINT UNSIGNED NOT NULL COMMENT '직업 ID',
    duty_id          INT UNSIGNED NOT NULL COMMENT '직무 ID',
    relevance_score  DECIMAL(5,2) COMMENT '연관 점수 (0~100), 계산 규칙 정해지기 전까지 NULL' CHECK (relevance_score BETWEEN 0 AND 100),
    required_count   TINYINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '충족 기준 과목 수' CHECK (required_count > 0),
    sort_order       SMALLINT NOT NULL DEFAULT 0 COMMENT '표시 순서',
    PRIMARY KEY (job_id, duty_id),
    KEY idx_job_duties_duty (duty_id),
    CONSTRAINT fk_job_duties_job  FOREIGN KEY (job_id)  REFERENCES jobs (id)       ON DELETE CASCADE,
    CONSTRAINT fk_job_duties_duty FOREIGN KEY (duty_id) REFERENCES ncs_duties (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='직업별 직무';

CREATE TABLE duty_courses (
    duty_id    INT UNSIGNED NOT NULL COMMENT '직무 ID',
    course_id  INT UNSIGNED NOT NULL COMMENT '과목 ID',
    weight     DECIMAL(5,4) NOT NULL DEFAULT 1.0000 COMMENT '기여도 (0~1), 능력단위 weight를 직무 단위로 합친 값' CHECK (weight > 0 AND weight <= 1),
    PRIMARY KEY (duty_id, course_id),
    KEY idx_duty_courses_course (course_id),
    CONSTRAINT fk_duty_courses_duty   FOREIGN KEY (duty_id)   REFERENCES ncs_duties (id) ON DELETE CASCADE,
    CONSTRAINT fk_duty_courses_course FOREIGN KEY (course_id) REFERENCES courses (id)    ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='직무별 관련 과목';

-- 직무 공통 능력 (NCS 직업기초능력: 영역 → 하위능력 → 요소, 추천·연결은 하위능력 단위)

CREATE TABLE ncs_competency_areas (
    id    TINYINT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '영역 ID',
    code  CHAR(4) NOT NULL COMMENT '영역코드 (0001)',
    name  VARCHAR(30) NOT NULL COMMENT '영역명 (의사소통능력)',
    UNIQUE KEY uq_ncs_competency_areas_code (code),
    UNIQUE KEY uq_ncs_competency_areas_name (name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='직무 공통 능력 영역';

CREATE TABLE ncs_competencies (
    id           SMALLINT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '하위능력 ID',
    area_id      TINYINT UNSIGNED NOT NULL COMMENT '영역 ID',
    code         CHAR(6) NOT NULL COMMENT '하위능력코드 (000101)',
    name         VARCHAR(30) NOT NULL COMMENT '하위능력명 (문서소통능력)',
    description  VARCHAR(300) NOT NULL COMMENT '하위능력 설명',
    UNIQUE KEY uq_ncs_competencies_code (code),
    UNIQUE KEY uq_ncs_competencies_name (name),
    KEY idx_ncs_competencies_area (area_id),
    CONSTRAINT fk_ncs_competencies_area FOREIGN KEY (area_id) REFERENCES ncs_competency_areas (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='직무 공통 능력 (하위능력, 추천·비교과 연결 단위)';

CREATE TABLE ncs_competency_elements (
    id             SMALLINT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '요소 ID',
    competency_id  SMALLINT UNSIGNED NOT NULL COMMENT '하위능력 ID',
    code           VARCHAR(20) NOT NULL COMMENT '요소코드 원문 (00010101_26v1)',
    name           VARCHAR(30) NOT NULL COMMENT '요소명 (문서이해능력)',
    UNIQUE KEY uq_ncs_competency_elements_code (code),
    UNIQUE KEY uq_ncs_competency_elements_name (competency_id, name),
    CONSTRAINT fk_ncs_competency_elements_competency FOREIGN KEY (competency_id) REFERENCES ncs_competencies (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='직무 공통 능력 요소';

CREATE TABLE job_ncs_competencies (
    job_id           SMALLINT UNSIGNED NOT NULL COMMENT '직업 ID',
    competency_id    SMALLINT UNSIGNED NOT NULL COMMENT '하위능력 ID',
    score            DECIMAL(5,4) NOT NULL COMMENT '직업 선택 → 이 능력의 추천 점수 (0~1)' CHECK (score BETWEEN 0 AND 1),
    competency_rank  SMALLINT UNSIGNED NOT NULL COMMENT '이 직업에서 능력 추천 순위 (1부터)' CHECK (competency_rank >= 1),
    reason           TEXT COMMENT '추천 이유',
    updated_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '계산일시',
    PRIMARY KEY (job_id, competency_id),
    UNIQUE KEY uq_job_ncs_competencies_rank (job_id, competency_rank),
    KEY idx_job_ncs_competencies_competency (competency_id),
    CONSTRAINT fk_job_ncs_competencies_job        FOREIGN KEY (job_id)        REFERENCES jobs (id)             ON DELETE CASCADE,
    CONSTRAINT fk_job_ncs_competencies_competency FOREIGN KEY (competency_id) REFERENCES ncs_competencies (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='직업 → 직무 공통 능력 추천 (직업을 먼저 고른 경우)';

CREATE TABLE track_set_ncs_competencies (
    id               INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '추천 ID',
    track1_id        SMALLINT UNSIGNED NOT NULL COMMENT '트랙 2개면 작은 쪽 트랙 ID, 학과 1개면 학과 (tracks.kind = 학과)',
    track2_id        SMALLINT UNSIGNED COMMENT '트랙 2개면 큰 쪽 트랙 ID, 학과 1개면 NULL',
    track2_key       SMALLINT UNSIGNED AS (IFNULL(track2_id, 0)) VIRTUAL COMMENT '중복 방지용 (학과 1개는 0)',
    competency_id    SMALLINT UNSIGNED NOT NULL COMMENT '하위능력 ID',
    score            DECIMAL(5,4) NOT NULL COMMENT '트랙 세트·학과 선택 → 이 능력의 추천 점수 (0~1)' CHECK (score BETWEEN 0 AND 1),
    competency_rank  SMALLINT UNSIGNED NOT NULL COMMENT '이 트랙 세트·학과에서 능력 추천 순위 (1부터)' CHECK (competency_rank >= 1),
    reason           TEXT COMMENT '추천 이유',
    updated_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '계산일시',
    UNIQUE KEY uq_track_set_ncs_competencies_set (track1_id, track2_key, competency_id),
    UNIQUE KEY uq_track_set_ncs_competencies_rank (track1_id, track2_key, competency_rank),
    KEY idx_track_set_ncs_competencies_competency (competency_id),
    CONSTRAINT chk_track_set_ncs_competencies_order CHECK (track1_id < track2_id),
    CONSTRAINT fk_track_set_ncs_competencies_track1     FOREIGN KEY (track1_id)     REFERENCES tracks (id)           ON DELETE CASCADE,
    CONSTRAINT fk_track_set_ncs_competencies_track2     FOREIGN KEY (track2_id)     REFERENCES tracks (id)           ON DELETE CASCADE,
    CONSTRAINT fk_track_set_ncs_competencies_competency FOREIGN KEY (competency_id) REFERENCES ncs_competencies (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='트랙 세트·학과 → 직무 공통 능력 추천 (트랙 세트·학과를 먼저 고른 경우)';

-- 사용자

CREATE TABLE users (
    id                   BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '사용자 ID',
    login_id             VARCHAR(30)  NOT NULL COMMENT '아이디 (학번)',
    password_hash        VARCHAR(255) NOT NULL COMMENT '비밀번호 해시 (scrypt$n$r$p$salt$hash, 평문 저장 금지)',
    name                 VARCHAR(50)  NOT NULL COMMENT '이름',
    department_id        SMALLINT UNSIGNED COMMENT '학과 ID (첫 번째 전공 트랙·학과가 속한 학부)',
    college              VARCHAR(50)  COMMENT '단과대학',
    enrollment_status    VARCHAR(20)  COMMENT '학적 상태 원문 (재학, 재학(졸업예정) 등)',
    admission_year       SMALLINT UNSIGNED COMMENT '입학연도 (가상 학생은 학번 앞 2자리로 계산: 2471256 → 2024)',
    cumulative_gpa       DECIMAL(3,2) COMMENT '누적 평점 (4.5 만점), 이수 학기가 없으면 NULL' CHECK (cumulative_gpa BETWEEN 0 AND 4.5),
    completed_semesters  TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '이수를 마친 학기 수 (0~8, 8이면 4학년 2학기까지 모두 이수)' CHECK (completed_semesters <= 8),
    current_semester_no  TINYINT UNSIGNED COMMENT '현재 학기 (1~8)' CHECK (current_semester_no BETWEEN 1 AND 8),
    selected_job_id      SMALLINT UNSIGNED COMMENT '선택한 직업 ID',
    last_login_at        DATETIME COMMENT '마지막 로그인',
    created_at           DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '가입일시',
    updated_at           DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '수정일시',
    UNIQUE KEY uq_users_login_id (login_id),
    CONSTRAINT fk_users_dept FOREIGN KEY (department_id)   REFERENCES departments (id),
    CONSTRAINT fk_users_job  FOREIGN KEY (selected_job_id) REFERENCES jobs (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='사용자';

CREATE TABLE user_tracks (
    user_id   BIGINT UNSIGNED NOT NULL COMMENT '사용자 ID',
    track_id  SMALLINT UNSIGNED NOT NULL COMMENT '트랙 ID',
    priority  TINYINT UNSIGNED NOT NULL COMMENT '1=제1트랙, 2=제2트랙' CHECK (priority IN (1, 2)),
    PRIMARY KEY (user_id, priority),
    UNIQUE KEY uq_user_tracks_track (user_id, track_id),
    CONSTRAINT fk_user_tracks_user  FOREIGN KEY (user_id)  REFERENCES users (id) ON DELETE CASCADE,
    CONSTRAINT fk_user_tracks_track FOREIGN KEY (track_id) REFERENCES tracks (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='사용자 트랙';

-- 수강·로드맵

CREATE TABLE user_completed_courses (
    id           BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '이수 기록 ID',
    user_id      BIGINT UNSIGNED NOT NULL COMMENT '사용자 ID',
    course_id    INT UNSIGNED COMMENT '과목 ID, 과목 목록에 없으면 NULL',
    course_code  VARCHAR(20) COMMENT '학수번호 원문 (과목 목록에 없어도 남김)',
    course_name  VARCHAR(100) NOT NULL COMMENT '과목명',
    credits      TINYINT UNSIGNED NOT NULL COMMENT '학점' CHECK (credits <= 9),
    category     VARCHAR(20) COMMENT '이수구분 원문 (필수교양, 전공지정(전필) 등)',
    semester_no  TINYINT UNSIGNED NOT NULL COMMENT '수강 학기 (1~8)' CHECK (semester_no BETWEEN 1 AND 8),
    taken_year   SMALLINT UNSIGNED COMMENT '수강 연도',
    taken_term   VARCHAR(4) COMMENT '1, 2, 여름, 겨울' CHECK (taken_term IN ('1', '2', '여름', '겨울')),
    grade        VARCHAR(2) COMMENT '성적, 수강 중이면 NULL',
    grade_point  DECIMAL(3,2) COMMENT '평점, 수강 중이면 NULL' CHECK (grade_point BETWEEN 0 AND 4.5),
    in_progress  BOOLEAN NOT NULL DEFAULT FALSE COMMENT '수강 중',
    sort_order   SMALLINT NOT NULL DEFAULT 0 COMMENT '학기 안 표시 순서',
    source       VARCHAR(10) NOT NULL DEFAULT 'manual' COMMENT '직접 입력(manual) / 가져옴(import)' CHECK (source IN ('manual', 'import')),
    imported_at  DATETIME COMMENT '가져온 일시',
    created_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '등록일시',
    UNIQUE KEY uq_completed_course (user_id, course_id, semester_no),
    KEY idx_completed_user (user_id, semester_no),
    CONSTRAINT fk_completed_user   FOREIGN KEY (user_id)   REFERENCES users (id) ON DELETE CASCADE,
    CONSTRAINT fk_completed_course FOREIGN KEY (course_id) REFERENCES courses (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='들은 과목';

CREATE TABLE roadmaps (
    id          BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '로드맵 ID',
    user_id     BIGINT UNSIGNED COMMENT '사용자 ID, 직업 기본 로드맵은 NULL',
    job_id      SMALLINT UNSIGNED NOT NULL COMMENT '직업 ID',
    job_rank    SMALLINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '추천 트랙 세트·학과 순위 (job_track_matches.job_rank)' CHECK (job_rank >= 1),
    owner_key   BIGINT UNSIGNED AS (IFNULL(user_id, 0)) VIRTUAL COMMENT '중복 방지용 (기본 로드맵은 0)',
    created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '생성일시',
    updated_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '수정일시',
    UNIQUE KEY uq_roadmaps_job_owner (job_id, owner_key, job_rank),
    CONSTRAINT fk_roadmaps_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
    CONSTRAINT fk_roadmaps_job  FOREIGN KEY (job_id)  REFERENCES jobs (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='직업·추천 트랙 세트(학과)별 로드맵';

-- 로드맵 본체(roadmaps)는 직업·트랙 세트마다 1개를 같이 쓰고, 유저별 구분은 이 표로 함
-- roadmaps로 FK를 걸지 않음: 직업을 다시 분석하면 본체가 지워지는데, 유저 기록까지 지워지면 안 됨
CREATE TABLE user_roadmaps (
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

CREATE TABLE roadmap_courses (
    roadmap_id   BIGINT UNSIGNED NOT NULL COMMENT '로드맵 ID',
    course_id    INT UNSIGNED NOT NULL COMMENT '과목 ID',
    semester_no  TINYINT UNSIGNED NOT NULL COMMENT '들을 학기 (1~8)' CHECK (semester_no BETWEEN 1 AND 8),
    added_at     DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '추가일시',
    PRIMARY KEY (roadmap_id, course_id),
    KEY idx_roadmap_courses_course (course_id),
    CONSTRAINT fk_roadmap_courses_roadmap FOREIGN KEY (roadmap_id) REFERENCES roadmaps (id) ON DELETE CASCADE,
    CONSTRAINT fk_roadmap_courses_course  FOREIGN KEY (course_id)  REFERENCES courses (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='로드맵에 담은 과목';

CREATE TABLE roadmap_ncs_competencies (
    roadmap_id     BIGINT UNSIGNED NOT NULL COMMENT '로드맵 ID',
    competency_id  SMALLINT UNSIGNED NOT NULL COMMENT '하위능력 ID',
    source         VARCHAR(10) NOT NULL COMMENT '추천 출처: 직업(job) / 트랙 세트·학과(track_set)' CHECK (source IN ('job', 'track_set')),
    sort_order     SMALLINT NOT NULL DEFAULT 0 COMMENT '표시 순서',
    added_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '추가일시',
    PRIMARY KEY (roadmap_id, competency_id),
    KEY idx_roadmap_ncs_competencies_competency (competency_id),
    CONSTRAINT fk_roadmap_ncs_competencies_roadmap    FOREIGN KEY (roadmap_id)    REFERENCES roadmaps (id) ON DELETE CASCADE,
    CONSTRAINT fk_roadmap_ncs_competencies_competency FOREIGN KEY (competency_id) REFERENCES ncs_competencies (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='로드맵에 담은 직무 공통 능력';

-- 비교과

CREATE TABLE programs (
    id              INT UNSIGNED PRIMARY KEY COMMENT '비교과 포털 프로그램 번호 (자동 증가 아님)',
    status_filter   VARCHAR(30) NOT NULL COMMENT '수집 시점의 상태 원문 (open/wait), 현재 모집 여부는 신청 기간으로 판단',
    title           VARCHAR(200) NOT NULL COMMENT '프로그램명',
    url             VARCHAR(255) NOT NULL COMMENT '상세 페이지 주소',
    department      VARCHAR(100) NOT NULL COMMENT '운영 부서 (행정부서 포함, departments와 별개)',
    department_sub  VARCHAR(100) COMMENT '세부 부서',
    category        VARCHAR(50) NOT NULL COMMENT '분류 (학습역량강화 등)',
    category_sub    VARCHAR(50) COMMENT '세부 분류 (특강·워크숍 등)',
    contact_email   VARCHAR(255) COMMENT '문의 이메일',
    contact_phone   VARCHAR(50) COMMENT '문의 전화',
    place           VARCHAR(200) COMMENT '장소',
    target          VARCHAR(200) COMMENT '모집 대상',
    grade           VARCHAR(100) COMMENT '대상 학년/성별 원문',
    apply_start     DATETIME NOT NULL COMMENT '신청 시작 (UTC, 한국 시간 -9시간)',
    apply_end       DATETIME NOT NULL COMMENT '신청 마감 (UTC, 한국 시간 -9시간)',
    run_start       DATETIME NOT NULL COMMENT '운영 시작 (UTC, 한국 시간 -9시간)',
    run_end         DATETIME NOT NULL COMMENT '운영 종료 (UTC, 한국 시간 -9시간)',
    point           SMALLINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '비교과 포인트 (역량 점수 합과 다를 수 있음)',
    summary         TEXT COMMENT '요약',
    detail_text     TEXT COMMENT '상세 내용',
    created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '등록일시',
    updated_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '수정일시',
    KEY idx_programs_apply_end (apply_end),
    KEY idx_programs_category (category),
    CONSTRAINT chk_programs_apply CHECK (apply_start <= apply_end),
    CONSTRAINT chk_programs_run   CHECK (run_start <= run_end)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='비교과 프로그램';

CREATE TABLE program_competencies (
    program_id  INT UNSIGNED NOT NULL COMMENT '프로그램 ID',
    competency  VARCHAR(30) NOT NULL COMMENT '핵심역량명 (창의력, 융합능력 등)',
    score       DECIMAL(6,2) NOT NULL COMMENT '역량 점수 (0점도 저장)' CHECK (score >= 0),
    PRIMARY KEY (program_id, competency),
    KEY idx_program_competencies_score (competency, score),
    CONSTRAINT fk_program_competencies_program FOREIGN KEY (program_id) REFERENCES programs (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='프로그램별 핵심역량 점수';

CREATE TABLE program_ncs_competencies (
    program_id     INT UNSIGNED NOT NULL COMMENT '프로그램 ID',
    competency_id  SMALLINT UNSIGNED NOT NULL COMMENT '하위능력 ID',
    score          DECIMAL(5,4) NOT NULL COMMENT '이 프로그램이 능력을 기르는 정도 (0~1)' CHECK (score BETWEEN 0 AND 1),
    reason         TEXT COMMENT '연결 이유',
    updated_at     DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '계산일시',
    PRIMARY KEY (program_id, competency_id),
    KEY idx_program_ncs_competencies_score (competency_id, score),
    CONSTRAINT fk_program_ncs_competencies_program    FOREIGN KEY (program_id)    REFERENCES programs (id)         ON DELETE CASCADE,
    CONSTRAINT fk_program_ncs_competencies_competency FOREIGN KEY (competency_id) REFERENCES ncs_competencies (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='비교과 프로그램 ↔ 직무 공통 능력';

CREATE TABLE roadmap_programs (
    roadmap_id     BIGINT UNSIGNED NOT NULL COMMENT '로드맵 ID',
    program_id     INT UNSIGNED NOT NULL COMMENT '프로그램 ID',
    competency_id  SMALLINT UNSIGNED COMMENT '추천 근거 하위능력 ID, 직접 담았으면 NULL',
    added_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '추가일시',
    PRIMARY KEY (roadmap_id, program_id),
    KEY idx_roadmap_programs_program (program_id),
    KEY idx_roadmap_programs_competency (competency_id),
    CONSTRAINT fk_roadmap_programs_roadmap    FOREIGN KEY (roadmap_id)    REFERENCES roadmaps (id)         ON DELETE CASCADE,
    CONSTRAINT fk_roadmap_programs_program    FOREIGN KEY (program_id)    REFERENCES programs (id)         ON DELETE CASCADE,
    CONSTRAINT fk_roadmap_programs_competency FOREIGN KEY (competency_id) REFERENCES ncs_competencies (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='로드맵에 담은 비교과 프로그램';

-- 학생 부가 정보 (개인정보: 검색·CRAG에서 읽지 않음)

CREATE TABLE user_certificates (
    user_id         BIGINT UNSIGNED NOT NULL COMMENT '사용자 ID',
    sort_order      SMALLINT NOT NULL COMMENT '표시 순서',
    name            VARCHAR(100) NOT NULL COMMENT '자격증명',
    issuer          VARCHAR(100) COMMENT '발급 기관',
    acquired_label  VARCHAR(50) COMMENT '취득 시기 원문 (2학년 1학기 방학)',
    PRIMARY KEY (user_id, sort_order),
    CONSTRAINT fk_user_certificates_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='사용자 자격증';

CREATE TABLE user_programs (
    user_id       BIGINT UNSIGNED NOT NULL COMMENT '사용자 ID',
    sort_order    SMALLINT NOT NULL COMMENT '표시 순서',
    program_id    INT UNSIGNED COMMENT '비교과 프로그램 ID, programs.title과 이름이 정확히 같을 때만 연결 (없으면 NULL)',
    name          VARCHAR(200) NOT NULL COMMENT '프로그램명 원문',
    points        SMALLINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '받은 비교과 포인트',
    period_start  DATE COMMENT '참여 시작일',
    period_end    DATE COMMENT '참여 종료일',
    completed     BOOLEAN NOT NULL DEFAULT FALSE COMMENT '이수 완료',
    PRIMARY KEY (user_id, sort_order),
    KEY idx_user_programs_program (program_id),
    CONSTRAINT fk_user_programs_user    FOREIGN KEY (user_id)    REFERENCES users (id)    ON DELETE CASCADE,
    CONSTRAINT fk_user_programs_program FOREIGN KEY (program_id) REFERENCES programs (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='사용자 비교과 이수 이력';

-- 학생 직무분석 (개인정보: 검색·CRAG에서 읽지 않음, companies만 공개 정보)

CREATE TABLE user_job_analyses (
    user_id       BIGINT UNSIGNED PRIMARY KEY COMMENT '사용자 ID',
    status_label  VARCHAR(100) NOT NULL COMMENT '화면용 상태 문구 (2학년 2학기까지 이수 (70학점, 평점 3.23))',
    summary       TEXT COMMENT '한 줄 요약',
    updated_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '계산일시',
    CONSTRAINT fk_user_job_analyses_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='사용자 직무분석 요약';

CREATE TABLE user_competencies (
    user_id     BIGINT UNSIGNED NOT NULL COMMENT '사용자 ID',
    ncs_code    VARCHAR(10) NOT NULL COMMENT 'NCS 세분류 코드 (ncs_duties.code와 같은 체계, FK 없음)',
    name        VARCHAR(100) NOT NULL COMMENT '역량명 (NCS 세분류명)',
    level       TINYINT UNSIGNED NOT NULL COMMENT '역량 수준 (0~100)' CHECK (level <= 100),
    grid_row    TINYINT UNSIGNED NOT NULL COMMENT '화면 배치 행',
    grid_col    TINYINT UNSIGNED NOT NULL COMMENT '화면 배치 열',
    sort_order  SMALLINT NOT NULL DEFAULT 0 COMMENT '표시 순서',
    PRIMARY KEY (user_id, ncs_code),
    CONSTRAINT fk_user_competencies_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='사용자 직무 역량';

CREATE TABLE user_competency_courses (
    user_id      BIGINT UNSIGNED NOT NULL COMMENT '사용자 ID',
    ncs_code     VARCHAR(10) NOT NULL COMMENT 'NCS 세분류 코드',
    course_code  VARCHAR(20) NOT NULL COMMENT '근거 과목 학수번호',
    course_id    INT UNSIGNED COMMENT '과목 ID, 과목 목록에 없으면 NULL',
    sort_order   SMALLINT NOT NULL DEFAULT 0 COMMENT '표시 순서',
    PRIMARY KEY (user_id, ncs_code, course_code),
    CONSTRAINT fk_user_competency_courses_competency FOREIGN KEY (user_id, ncs_code) REFERENCES user_competencies (user_id, ncs_code) ON DELETE CASCADE,
    CONSTRAINT fk_user_competency_courses_course     FOREIGN KEY (course_id) REFERENCES courses (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='사용자 직무 역량의 근거 과목';

CREATE TABLE user_common_competencies (
    user_id         BIGINT UNSIGNED NOT NULL COMMENT '사용자 ID',
    competency_key  VARCHAR(30) NOT NULL COMMENT '공통 역량 키 (communication, teamwork 등, ncs_competencies와 별개)',
    name            VARCHAR(30) NOT NULL COMMENT '공통 역량명 (의사소통 등)',
    level           TINYINT UNSIGNED NOT NULL COMMENT '역량 수준 (0~100)' CHECK (level <= 100),
    evidence        TEXT COMMENT '근거 설명',
    sort_order      SMALLINT NOT NULL DEFAULT 0 COMMENT '표시 순서',
    PRIMARY KEY (user_id, competency_key),
    CONSTRAINT fk_user_common_competencies_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='사용자 공통 역량';

CREATE TABLE companies (
    id           SMALLINT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '기업 ID',
    code         VARCHAR(50) NOT NULL COMMENT '프론트용 키 (sk-hynix)',
    name         VARCHAR(100) NOT NULL COMMENT '기업명',
    industry     VARCHAR(100) COMMENT '업종',
    website      VARCHAR(255) COMMENT '홈페이지',
    description  TEXT COMMENT '기업 소개 (공개 사업 내용 요약)',
    UNIQUE KEY uq_companies_code (code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='기업 (공개 정보)';

CREATE TABLE user_company_matches (
    id            BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '추천 ID',
    user_id       BIGINT UNSIGNED NOT NULL COMMENT '사용자 ID',
    company_id    SMALLINT UNSIGNED NOT NULL COMMENT '기업 ID',
    role          VARCHAR(100) NOT NULL COMMENT '추천 직무 (같은 기업도 학생마다 다를 수 있음)',
    pick          BOOLEAN NOT NULL DEFAULT FALSE COMMENT '부기픽 (대표 추천)',
    advice        TEXT COMMENT '조언 문구',
    certificates  JSON NOT NULL COMMENT '권장 자격증 문자열 배열',
    next_steps    JSON NOT NULL COMMENT '다음 할 일 문자열 배열 (졸업예정자용, 없으면 [])',
    sort_order    SMALLINT NOT NULL DEFAULT 0 COMMENT '표시 순서',
    UNIQUE KEY uq_user_company_matches (user_id, company_id),
    KEY idx_user_company_matches_company (company_id),
    CONSTRAINT fk_user_company_matches_user    FOREIGN KEY (user_id)    REFERENCES users (id)     ON DELETE CASCADE,
    CONSTRAINT fk_user_company_matches_company FOREIGN KEY (company_id) REFERENCES companies (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='사용자별 추천 기업';

CREATE TABLE user_company_requirements (
    match_id        BIGINT UNSIGNED NOT NULL COMMENT '추천 ID',
    competency_key  VARCHAR(30) NOT NULL COMMENT 'NCS 세분류 코드(user_competencies.ncs_code) 또는 공통 역량 키',
    required        TINYINT UNSIGNED NOT NULL COMMENT '기업 요구 수준 (0~100)' CHECK (required <= 100),
    sort_order      SMALLINT NOT NULL DEFAULT 0 COMMENT '표시 순서',
    PRIMARY KEY (match_id, competency_key),
    CONSTRAINT fk_user_company_requirements_match FOREIGN KEY (match_id) REFERENCES user_company_matches (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='추천 기업의 역량 요구 수준';

CREATE TABLE user_company_courses (
    match_id     BIGINT UNSIGNED NOT NULL COMMENT '추천 ID',
    course_code  VARCHAR(20) NOT NULL COMMENT '추천 과목 학수번호',
    course_id    INT UNSIGNED COMMENT '과목 ID, 과목 목록에 없으면 NULL',
    course_name  VARCHAR(100) NOT NULL COMMENT '과목명',
    semester_no  TINYINT UNSIGNED NOT NULL COMMENT '들을 학기 (1~8)' CHECK (semester_no BETWEEN 1 AND 8),
    sort_order   SMALLINT NOT NULL DEFAULT 0 COMMENT '표시 순서',
    PRIMARY KEY (match_id, course_code),
    CONSTRAINT fk_user_company_courses_match  FOREIGN KEY (match_id)  REFERENCES user_company_matches (id) ON DELETE CASCADE,
    CONSTRAINT fk_user_company_courses_course FOREIGN KEY (course_id) REFERENCES courses (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='추천 기업을 위한 추천 과목';
