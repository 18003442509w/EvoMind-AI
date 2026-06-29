import asyncio
from enum import Enum

from models.database import async_session
from sqlalchemy import text


class HealthStatus(str, Enum):
    OK = "ok"
    DEGRADED = "degraded"
    DOWN = "down"


class SelfHealing:
    """Automatic recovery strategies for common failures."""

    async def heal_redis(self) -> bool:
        """Attempt to reconnect to Redis."""
        import redis.asyncio as redis
        from config import settings

        for attempt in range(3):
            try:
                r = redis.from_url(settings.REDIS_URL)
                await r.ping()
                await r.aclose()
                return True
            except Exception:
                await asyncio.sleep(1)
        return False

    async def heal_postgres(self) -> bool:
        """Attempt to reconnect to PostgreSQL."""
        for attempt in range(3):
            try:
                async with async_session() as session:
                    await session.execute(text("SELECT 1"))
                return True
            except Exception:
                await asyncio.sleep(1)
        return False

    async def heal_neo4j(self) -> bool:
        """Attempt to reconnect to Neo4j."""
        from neo4j import GraphDatabase
        from config import settings

        for attempt in range(3):
            try:
                driver = GraphDatabase.driver(
                    settings.NEO4J_URI,
                    auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD),
                )
                with driver.session() as session:
                    session.run("RETURN 1")
                driver.close()
                return True
            except Exception:
                await asyncio.sleep(1)
        return False

    def get_health_recommendation(self, component_states: dict[str, HealthStatus]) -> list[str]:
        """Generate actionable recommendations based on component health."""
        recommendations = []

        if component_states.get("redis") == HealthStatus.DOWN:
            recommendations.append("Redis 不可用 — 已降级跳过缓存，会话将无法持久化")
        if component_states.get("neo4j") == HealthStatus.DOWN:
            recommendations.append("Neo4j 不可用 — 图谱检索已回退，建议检查容器状态: docker compose ps neo4j")
        if component_states.get("postgres") == HealthStatus.DOWN:
            recommendations.append("PostgreSQL 不可用 — 这是关键故障，建议立即检查: docker compose logs postgres")
        if component_states.get("deepseek_api") == HealthStatus.DOWN:
            recommendations.append("DeepSeek API 不可用 — 检查网络连接和 API Key 有效性")
        if component_states.get("vault") == HealthStatus.DEGRADED:
            recommendations.append("Vault 目录权限异常 — 检查挂载: docker compose exec backend ls -la /vault")

        if not recommendations:
            recommendations.append("所有系统正常 ✅")

        return recommendations


self_healing = SelfHealing()
