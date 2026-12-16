"""로드맵 API 테스트 (샘플 저장소 사용, LLM·DB 없이)

backend 폴더에서 실행:
    python -m unittest discover -s tests/server -t .
"""
import unittest

from fastapi.testclient import TestClient

from app.batch.job_builder import JobRoadmapBuilder
from app.main import app
from app.server.api.deps import get_build_service, get_repository
from app.server.repositories.roadmap_repository import DEFAULT_SAMPLE_PATH, SampleRoadmapRepository
from app.server.services.build_service import RoadmapBuildService

from tests.batch.fakes import FakeFinder, FakeLinker
from tests.trace import TraceTestCase

client = TestClient(app)
JOB = "백엔드 개발자"


class RoadmapApiTest(TraceTestCase):
    # ------------------------------------------------------------------
    # 테스트마다 새 저장소(파일에 안 씀) + 테스트용 분석기로 교체
    #   - 모바일 앱 개발자를 분석하면 모바일프로그래밍 과목에 연결 1개가 생김
    # ------------------------------------------------------------------
    def setUp(self):
        super().setUp()
        self.repo = SampleRoadmapRepository(store_path=None)
        self.linker = FakeLinker()
        self.builds = RoadmapBuildService(
            self.repo,
            builder_factory=lambda: JobRoadmapBuilder(
                self.repo, FakeFinder(self.repo, ["모바일프로그래밍"]), self.linker
            ),
        )
        app.dependency_overrides[get_repository] = lambda: self.repo
        app.dependency_overrides[get_build_service] = lambda: self.builds

    def tearDown(self):
        app.dependency_overrides.clear()
        super().tearDown()

    def call(self, url, params):
        self.show("참고 데이터", f"샘플 저장소 {DEFAULT_SAMPLE_PATH.name}")
        self.show("요청", {"GET": url, "params": params})
        res = client.get(url, params=params)
        self.result("응답 코드", res.status_code)
        return res

    # ------------------------------------------------------------------
    # 화면 1: 전체 학기 로드맵
    # ------------------------------------------------------------------
    def test_roadmap_has_all_semesters_in_order(self):
        """화면 1: 1-1 ~ 4-2 학기가 순서대로 모두 나옴"""
        res = self.call("/roadmap", {"job": JOB})
        sems = [s["semester"] for s in res.json()["semesters"]]
        self.result("학기 순서", sems)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(sems, ["1-1", "1-2", "2-1", "2-2", "3-1", "3-2", "4-1", "4-2"])

    def test_related_courses_come_first(self):
        """화면 1: 학기 안에서 선택한 직무와 관련도 높은 과목이 위로 옴 (2-2학기 확인)"""
        res = self.call("/roadmap", {"job": JOB}).json()
        sem_2_2 = next(s for s in res["semesters"] if s["semester"] == "2-2")
        self.result("2-2학기 과목 순서", [f'{c["name"]}({c["relevance"]})' for c in sem_2_2["courses"]])
        self.assertEqual(sem_2_2["courses"][0]["name"], "서버프로그래밍")
        self.assertEqual(sem_2_2["courses"][0]["relevance"], "high")

    def test_ncs_coverage(self):
        """화면 1: NCS 커버율 (커버된 수 + 부족한 수 = 전체 수)"""
        cov = self.call("/roadmap", {"job": JOB}).json()["ncs_coverage"]
        self.result("NCS 커버율", cov)
        self.assertEqual(cov["covered"] + len(cov["missing"]), cov["total"])

    def test_unknown_job_404(self):
        """화면 1: 없는 직무를 넣으면 404"""
        res = self.call("/roadmap", {"job": "없는 직무"})
        self.result("응답 내용", res.json())
        self.assertEqual(res.status_code, 404)

    # ------------------------------------------------------------------
    # 화면 1: DB에 없는 직무 → 분석 중(202) → 분석 끝나면 로드맵(200)
    # ------------------------------------------------------------------
    def test_unprocessed_job_returns_202_then_ready(self):
        """분석 안 된 직무(모바일 앱 개발자): 202 분석 중 → 뒤에서 분석 → status ready → 200"""
        first = self.call("/roadmap", {"job": "모바일 앱 개발자"})
        self.result("첫 요청 응답", first.json())
        status = client.get("/roadmap/status", params={"job": "모바일 앱 개발자"}).json()
        self.result("분석 상태", status)
        second = client.get("/roadmap", params={"job": "모바일 앱 개발자"})
        self.result("두 번째 요청 응답 코드", second.status_code)
        self.assertEqual(first.status_code, 202)
        self.assertEqual(status["status"], "ready")
        self.assertEqual(second.status_code, 200)
        self.assertEqual(self.linker.called, ["모바일프로그래밍"])

    def test_processing_job_is_not_started_twice(self):
        """이미 분석 중인 직무는 다시 시작하지 않음 (같은 분석을 두 번 돌리지 않음)"""
        job = self.repo.find_job("모바일 앱 개발자")
        self.assertTrue(self.builds.try_start(job))
        self.assertFalse(self.builds.try_start(job))
        self.result("상태", self.builds.status(job))
        self.assertEqual(self.builds.status(job), "processing")

    # ------------------------------------------------------------------
    # 화면 2: 한 학기 상세
    # ------------------------------------------------------------------
    def test_semester_detail_selected_job_first(self):
        """화면 2: 과목별 관련 직무 중 선택한 직무가 맨 위, 다른 직무도 같이 나옴"""
        res = self.call("/roadmap/semester", {"job": JOB, "semester": "2-2"})
        server = next(c for c in res.json()["courses"] if c["name"] == "서버프로그래밍")
        self.result("서버프로그래밍의 관련 직무", [
            f'{j["name"]}{"*" if j["selected"] else ""} ({j["source"]}, {j["status"]})' for j in server["jobs"]
        ])
        self.assertEqual(res.status_code, 200)
        self.assertTrue(server["jobs"][0]["selected"])
        self.assertEqual(server["jobs"][0]["name"], JOB)
        self.assertGreaterEqual(len(server["jobs"]), 2)  # 다른 직무도 같이 나옴

    def test_invalid_semester_format_422(self):
        """화면 2: 학기 형식이 틀리면(5-3) 422"""
        res = self.call("/roadmap/semester", {"job": JOB, "semester": "5-3"})
        self.result("응답 내용", res.json()["detail"][0]["msg"])
        self.assertEqual(res.status_code, 422)


if __name__ == "__main__":
    unittest.main()
