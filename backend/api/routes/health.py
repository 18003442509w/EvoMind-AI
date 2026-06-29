import os
import shutil
import time

import httpx
import redis.asyncio as redis
from fastapi import APIRouter
from neo4j import GraphDatabase

from config import settings

router = APIRouter()


async def check_postgres() -> dict:
    start = time.perf_counter()
    try:
        from sqlalchemy import text
        from models.database import engine

        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        latency_ms = round((time.perf_counter() - start) * 1000, 1)
        return {"status": "ok", "latency_ms": latency_ms}
    except Exception as e:
        return {"status": "down", "error": str(e)}


async def check_neo4j() -> dict:
    start = time.perf_counter()
    try:
        driver = GraphDatabase.driver(settings.NEO4J_URI, auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD))
        with driver.session() as session:
            session.run("RETURN 1")
        driver.close()
        latency_ms = round((time.perf_counter() - start) * 1000, 1)
        return {"status": "ok", "latency_ms": latency_ms}
    except Exception as e:
        return {"status": "down", "error": str(e)}


async def check_redis() -> dict:
    start = time.perf_counter()
    try:
        r = redis.from_url(settings.REDIS_URL)
        await r.ping()
        await r.aclose()
        latency_ms = round((time.perf_counter() - start) * 1000, 1)
        return {"status": "ok", "latency_ms": latency_ms}
    except Exception as e:
        return {"status": "down", "error": str(e)}


async def check_deepseek() -> dict:
    start = time.perf_counter()
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{settings.DEEPSEEK_BASE_URL}/models",
                headers={"Authorization": f"Bearer {settings.DEEPSEEK_API_KEY}"},
                timeout=5.0,
            )
        latency_ms = round((time.perf_counter() - start) * 1000, 1)
        return {"status": "ok" if resp.status_code == 200 else "degraded", "latency_ms": latency_ms}
    except Exception as e:
        return {"status": "down", "error": str(e)}


async def check_reranker() -> dict:
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(f"{settings.RERANKER_URL}/health", timeout=5.0)
        return {"status": "ok" if resp.status_code == 200 else "down"}
    except Exception:
        return {"status": "down"}


def check_vault() -> dict:
    try:
        vault = settings.VAULT_PATH
        writable = os.access(vault, os.W_OK)
        readable = os.access(vault, os.R_OK)
        usage = shutil.disk_usage(vault)
        percent = round(usage.used / usage.total * 100, 1)
        return {
            "status": "ok" if readable and writable else "degraded",
            "readable": readable,
            "writable": writable,
            "disk_used_percent": percent,
        }
    except Exception as e:
        return {"status": "down", "error": str(e)}


@router.get("/live")
def liveness():
    return {"status": "alive"}


@router.get("/ready")
async def readiness():
    pg = await check_postgres()
    if pg["status"] != "ok":
        return {"status": "not_ready", "reason": f"postgres: {pg.get('error', 'unknown')}"}
    return {"status": "ready"}


@router.get("/status")
async def full_status():
    pg, neo, rds, ds, rrk, vault = await check_postgres(), await check_neo4j(), await check_redis(), await check_deepseek(), await check_reranker(), check_vault()

    overall = "healthy"
    if any(c["status"] == "down" for c in [pg, neo, rds, ds, vault]):
        overall = "critical"
    elif any(c["status"] == "degraded" for c in [pg, neo, rds, ds, vault]):
        overall = "degraded"

    return {
        "overall": overall,
        "timestamp": time.time(),
        "components": {
            "postgres": pg,
            "neo4j": neo,
            "redis": rds,
            "deepseek_api": ds,
            "reranker": rrk,
            "vault": vault,
        },
    }
