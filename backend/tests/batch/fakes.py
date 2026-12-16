"""배치 테스트 공용 샘플 데이터와 테스트용 구현체 (LLM, 네트워크 없이 테스트하기 위함)"""
from app.batch.link_extractor import LLMLinkExtractor
from app.crag.models import Action, CRAGEvidence, Document, Source
from app.server.domain.models import Course, CourseJobLink, Job
from app.server.repositories.roadmap_repository import SampleRoadmapRepository

COURSE = Course(id="c1", name="서버프로그래밍", semester="2-2")
COURSE_2 = Course(id="c2", name="데이터베이스", semester="2-2")
JOBS = [Job(id="job_backend", name="백엔드 개발자"), Job(id="job_mobile", name="모바일 앱 개발자")]
UNITS = {"job_backend": ["서버프로그램 구현"], "job_mobile": ["모바일 UI 구현"]}
GRAPH_DOC = Document(source=Source.GRAPH, content="서버프로그래밍 -[COVERS]-> 서버프로그램 구현")
WEB_DOC = Document(source=Source.WEB, content="웹 결과", url="https://example.com")


# ======================================================================
# 테스트용 LLM: chat_json이 항상 정해둔 응답을 돌려줌
# ======================================================================
class FakeLLM:
    def __init__(self, response):
        self.response = response

    def chat(self, prompt, system=""):
        return ""

    def chat_json(self, prompt):
        return self.response


# ======================================================================
# 테스트용 근거 수집기: fail_on 글자가 질문에 있으면 일부러 실패
# ======================================================================
class FakeCollector:
    def __init__(self, docs, fail_on=None):
        self.docs = docs
        self.fail_on = fail_on

    def collect_evidence(self, question):
        if self.fail_on and self.fail_on in question:
            raise RuntimeError(f"일부러 실패 (질문: {question})")
        return CRAGEvidence(action=Action.CORRECT, documents=self.docs)


# ======================================================================
# 테스트용 과목 분석기: 과목마다 "그 과목 - 모바일 앱 개발자" 연결 1개를 돌려줌
#   - fail_on에 과목 이름을 주면 그 과목에서 일부러 실패
# ======================================================================
class FakeLinker:
    def __init__(self, fail_on=None):
        self.fail_on = fail_on
        self.called = []

    def link(self, course):
        self.called.append(course.name)
        if course.name == self.fail_on:
            raise RuntimeError(f"일부러 실패 ({course.name})")
        return [CourseJobLink(course.id, "job_mobile", None, 0.8, "graph", "verified")]


# ======================================================================
# 테스트용 과목 후보 찾기: 정해둔 과목 이름을 돌려줌
# ======================================================================
class FakeFinder:
    def __init__(self, repo, names):
        self.repo = repo
        self.names = names
        self.called = 0

    def find_courses(self, job):
        self.called += 1
        return [c for c in self.repo.list_courses() if c.name in self.names]


def memory_repo():
    """샘플 데이터로 시작하고 파일에는 쓰지 않는 저장소 (백엔드 개발자만 분석된 상태)"""
    return SampleRoadmapRepository(store_path=None)


def make_extractor(response):
    return LLMLinkExtractor(FakeLLM(response), JOBS, UNITS, min_relevance=0.3)
