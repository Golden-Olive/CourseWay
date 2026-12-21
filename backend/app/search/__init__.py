"""검색 (자연어 질문 → 카드 + 설명)

구조 (설계 패턴)
- service.py    : Facade — 질문 이해 → 처리 → 답변 쓰기 흐름만
- cache.py      : Decorator — 같은 질문 답 저장
- routing.py    : Chain of Responsibility — 질문 종류별 처리 순서 (DB → CRAG → 웹)
- factory.py    : Factory + 의존성 주입 — 조립 (서버·터미널·테스트 공통)
- understand/   : 질문 이해 (intent.py LLM) → 과목 질문 교정 (course_hint.py 코드) → 이어 묻기 규칙 (context.py 코드)
                  → 종류 확인 (intent_check.py: LLM과 동시에 임베딩 분류, 다르고 임베딩도 확신할 때만 LLM 판정)
                  → 이름 찾기 (entity_search.py: 글자 + 별칭 + 임베딩, 과목은 묶음도) / 임베딩 (embedder.py) / 색인 파일 (entity_index.py)
- index_build.py: 검색 색인 만들기 (python -m app.search.index_build, 별칭 사전 + 이름 임베딩)
- handlers/     : Strategy — 질문 종류별 처리 (base.py에 Template Method 공통 단계)
- sources/      : 데이터 창구 — DB 이름 목록, 지식그래프(Adapter), NCS 파일
- presenters/   : 카드 데이터 만들기
- answer/       : 답변 쓰기 (writer.py LLM), 검사 (guard.py 코드)
"""
from .cache import CachedSearchService
from .factory import build_search_service
from .models import SearchAnswer, SearchContext
from .service import SearchService

__all__ = ["CachedSearchService", "SearchAnswer", "SearchContext", "SearchService", "build_search_service"]
