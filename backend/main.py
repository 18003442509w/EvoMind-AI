from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routes import health, intake, digest, output, retrieval, chat, dashboard
from models.database import init_db
from config import settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield


app = FastAPI(
    title="Synapse — 自进化AI知识库",
    description="AI-powered second brain with Obsidian vault, knowledge graph, and autonomous learning",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router, prefix="/health", tags=["health"])
app.include_router(intake.router, prefix="/api/intake", tags=["intake"])
app.include_router(digest.router, prefix="/api/digest", tags=["digest"])
app.include_router(output.router, prefix="/api/output", tags=["output"])
app.include_router(retrieval.router, prefix="/api/retrieval", tags=["retrieval"])
app.include_router(chat.router, prefix="/api/chat", tags=["chat"])
app.include_router(dashboard.router, prefix="/api/dashboard", tags=["dashboard"])
