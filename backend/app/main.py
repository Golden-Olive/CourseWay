from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .server.api.routers.search import router as search_router
from .server.api.routers.crag import router as crag_router
from .server.api.routers.roadmap import router as roadmap_router
from .server.api.routers.job_duties import router as job_duties_router
from .server.api.routers.fields import router as fields_router
from .server.api.routers.students import router as students_router
from .server.api.routers.user_roadmaps import router as user_roadmaps_router
from .server.api.routers.job_analysis import router as job_analysis_router
from .server.api.routers.sangsang import router as sangsang_router
from .server.api.routers.extracurricular import router as extracurricular_router
from .server.core.logging import setup_logging

setup_logging()

app = FastAPI(title="CourseWay API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {"status": "ok"}


app.include_router(roadmap_router)
app.include_router(job_duties_router)
app.include_router(fields_router)
app.include_router(students_router)
app.include_router(user_roadmaps_router)
app.include_router(job_analysis_router)
app.include_router(crag_router)
app.include_router(search_router)
app.include_router(sangsang_router)
app.include_router(extracurricular_router)
