from sqlalchemy import text

from models.database import async_session


class QualityMetrics:
    """Track AI output quality metrics."""

    async def get_summary_readability_distribution(self) -> dict:
        """Distribution of summary readability scores (from stored metadata)."""
        async with async_session() as session:
            result = await session.execute(text("SELECT COUNT(*) FROM notes"))
            total = result.scalar() or 0
            return {"total_notes": total, "readability": "pending_implementation"}

    async def get_confidence_distribution(self) -> dict:
        """Distribution of cross-analysis confidence levels."""
        async with async_session() as session:
            result = await session.execute(
                text("SELECT confidence, COUNT(*) as cnt FROM notes GROUP BY confidence")
            )
            dist = {r[0]: r[1] for r in result.fetchall()}
            return dist

    async def get_weekly_adoption_rate(self) -> float:
        """Estimate how much the user modified AI-generated weekly digests."""
        async with async_session() as session:
            result = await session.execute(
                text("SELECT COUNT(*) FROM notes WHERE summary IS NOT NULL")
            )
            return float(result.scalar() or 0)

    async def get_fabrication_rate(self) -> float:
        """Count notes with speculation markers vs total."""
        async with async_session() as session:
            total_result = await session.execute(text("SELECT COUNT(*) FROM notes"))
            total = total_result.scalar() or 1

            spec_result = await session.execute(
                text("SELECT COUNT(*) FROM notes WHERE content LIKE '%⚠️%'")
            )
            speculation_marked = spec_result.scalar() or 0

            return round(speculation_marked / total * 100, 1)


quality_metrics = QualityMetrics()
