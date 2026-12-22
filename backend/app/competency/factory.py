"""조립: 비교과 추천 서비스를 만드는 유일한 곳 (서버 deps, 사전 저장 CLI가 같이 씀)

- OpenAI 키가 없으면 LLM 없이 만듦 → 사전 저장된 것만으로 추천 (없는 직업은 빈 결과)
"""
import logging

from sqlalchemy.engine import Engine

from app.crag.config import CRAGConfig
from app.crag.llm import OpenAILLM

from .matching import JobCompetencyScorer, ProgramMatcher
from .repository import DBCompetencyRepository
from .service import ExtracurricularService
from .students import DbStudentPrograms

logger = logging.getLogger(__name__)


def default_llm():
    try:
        return OpenAILLM(model=CRAGConfig().llm_model)
    except RuntimeError as e:          # 예: OPENAI_API_KEY 없음
        logger.warning("[비교과] LLM 없이 시작 (사전 저장된 것만 추천): %s", e)
        return None


def build_extracurricular_service(engine: Engine, llm=None) -> ExtracurricularService:
    llm = llm if llm is not None else default_llm()
    return ExtracurricularService(DBCompetencyRepository(engine), ProgramMatcher(llm), JobCompetencyScorer(llm),
                                  DbStudentPrograms(engine))   # 학생 이수 내역: users + user_programs
