"""질문 종류별 처리 (Strategy): 모두 handle(query) → HandlerResult 또는 None"""
from .base import Handler
from .course import CourseInfoHandler
from .duty import DutyInfoHandler
from .evidence import EvidenceSource, KnowledgeHandler, SchoolInfoHandler
from .general import GeneralKnowledgeHandler
from .job import JobFinderHandler, JobInfoHandler
from .roadmap import RoadmapHandler, SemesterCoursesHandler
from .track import TrackCoursesHandler

__all__ = [
    "Handler", "CourseInfoHandler", "DutyInfoHandler", "KnowledgeHandler", "SchoolInfoHandler", "EvidenceSource",
    "GeneralKnowledgeHandler",
    "JobFinderHandler", "JobInfoHandler", "RoadmapHandler", "SemesterCoursesHandler", "TrackCoursesHandler",
]
