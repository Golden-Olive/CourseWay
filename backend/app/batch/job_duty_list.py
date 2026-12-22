"""배치 단계: 직업 → 필요한 직무 목록 만들기 (AI 호출 없음, 비용 0)

- 출처: input/ncs_job_titles_map.csv (NCS 직책 ↔ 직업코드 ↔ 세분류(직무))
- 결과 확인용 파일: output/job_duties/job_duties.csv (엑셀로 열기), job_duties.json (직업별로 묶음)
- DB에는 저장하지 않음: 화면의 '이 직업에 필요한 직무'는 배치가 [A] 직무 찾기 직후 저장한 job_duties를 읽음
  (job_builder.py, 그래프의 직업 → 직무 관계도 이 매핑 파일로 만든 것)

backend 폴더에서 실행:
    python -m app.batch.job_duty_list            # 확인용 파일 만들기
"""
import argparse
import csv
import json
import logging
from pathlib import Path

from app.helpers.config import GRAPH_DIR, NCS_JOB_TITLES_CSV
from app.repositories.ncs_files import JobDutyRow, load_job_duties, read_csv

logger = logging.getLogger(__name__)

DEFAULT_OUT_DIR = GRAPH_DIR / "job_duties"


def job_names(path: Path = NCS_JOB_TITLES_CSV) -> dict[str, str]:
    return {r["직업코드"].strip(): r["직업명"].strip() for r in read_csv(path)}


def write_files(job_duties: dict[str, list[JobDutyRow]], names: dict[str, str], out_dir: Path) -> tuple[Path, Path]:
    """확인용 파일 (CSV: 한 줄 = 직업-직무 연결, JSON: 직업별로 묶음)"""
    out_dir.mkdir(parents=True, exist_ok=True)
    csv_path, json_path = out_dir / "job_duties.csv", out_dir / "job_duties.json"
    with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:      # utf-8-sig: 엑셀에서 한글이 안 깨짐
        w = csv.writer(f)
        w.writerow(["직업코드", "직업명", "순서", "세분류코드", "세분류명", "직책수", "직책수준"])
        for job, rows in sorted(job_duties.items()):
            for i, r in enumerate(rows, 1):
                w.writerow([job, names.get(job, ""), i, r.duty_code, r.duty_name, r.title_count,
                            ",".join(map(str, r.levels))])
    data = [{"code": job, "name": names.get(job, ""),
             "duties": [{"code": r.duty_code, "name": r.duty_name, "title_count": r.title_count, "levels": list(r.levels)}
                        for r in rows]}
            for job, rows in sorted(job_duties.items())]
    json_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return csv_path, json_path


def summary(job_duties: dict[str, list[JobDutyRow]], names: dict[str, str]) -> list[str]:
    sizes = [len(v) for v in job_duties.values()] or [0]
    lines = [f"직업 {len(job_duties)}개, 직업-직무 연결 {sum(sizes)}개 "
             f"(직업당 직무 최소 {min(sizes)}, 최대 {max(sizes)}, 평균 {sum(sizes) / max(len(job_duties), 1):.1f})",
             f"직무가 1개뿐인 직업 {sum(1 for s in sizes if s == 1)}개",
             f"직업 목록(ncs_job_titles.csv)에 있는데 직무가 없는 직업 {len(set(names) - set(job_duties))}개"]
    for job in sorted(job_duties)[:3]:                                     # 예시 3개
        lines.append(f"  예) {names.get(job, job)}: " + ", ".join(f"{r.duty_name}({r.title_count})" for r in job_duties[job]))
    return lines


def main() -> None:
    p = argparse.ArgumentParser(description="직업 → 필요한 직무 목록 (NCS 매핑 파일, AI 없음)")
    p.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR, help="확인용 파일 폴더 (기본: output/job_duties)")
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    job_duties = load_job_duties()
    names = job_names()
    csv_path, json_path = write_files(job_duties, names, args.out_dir)
    for line in summary(job_duties, names):
        logger.info("[직무 목록] %s", line)
    logger.info("[직무 목록] 확인용 파일: %s, %s", csv_path, json_path)


if __name__ == "__main__":
    main()
