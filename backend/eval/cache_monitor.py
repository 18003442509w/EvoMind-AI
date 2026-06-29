import redis.asyncio as redis

from config import settings

r = redis.from_url(settings.REDIS_URL, decode_responses=True)


class CacheMonitor:
    """Monitor cache hit rates across the multi-level cache system."""

    def __init__(self):
        self.stats = {
            "l1_query": {"hits": 0, "misses": 0},
            "l2_embedding": {"hits": 0, "misses": 0},
            "l3_summary": {"hits": 0, "misses": 0},
        }

    async def record_l1_hit(self):
        self.stats["l1_query"]["hits"] += 1
        await r.incr("cache:l1:hits")

    async def record_l1_miss(self):
        self.stats["l1_query"]["misses"] += 1
        await r.incr("cache:l1:misses")

    async def record_l2_hit(self):
        self.stats["l2_embedding"]["hits"] += 1
        await r.incr("cache:l2:hits")

    async def record_l2_miss(self):
        self.stats["l2_embedding"]["misses"] += 1
        await r.incr("cache:l2:misses")

    async def record_l3_hit(self):
        self.stats["l3_summary"]["hits"] += 1
        await r.incr("cache:l3:hits")

    async def record_l3_miss(self):
        self.stats["l3_summary"]["misses"] += 1
        await r.incr("cache:l3:misses")

    async def get_metrics(self) -> dict:
        """Get current cache metrics."""
        l1_hits = await _get_int("cache:l1:hits") + self.stats["l1_query"]["hits"]
        l1_misses = await _get_int("cache:l1:misses") + self.stats["l1_query"]["misses"]
        l2_hits = await _get_int("cache:l2:hits") + self.stats["l2_embedding"]["hits"]
        l2_misses = await _get_int("cache:l2:misses") + self.stats["l2_embedding"]["misses"]
        l3_hits = await _get_int("cache:l3:hits") + self.stats["l3_summary"]["hits"]
        l3_misses = await _get_int("cache:l3:misses") + self.stats["l3_summary"]["misses"]

        def rate(hits, misses):
            total = hits + misses
            return round(hits / total * 100, 1) if total > 0 else 0.0

        return {
            "l1_hit_rate": rate(l1_hits, l1_misses),
            "l2_hit_rate": rate(l2_hits, l2_misses),
            "l3_hit_rate": rate(l3_hits, l3_misses),
            "l1_total": l1_hits + l1_misses,
            "l2_total": l2_hits + l2_misses,
            "l3_total": l3_hits + l3_misses,
        }


async def _get_int(key: str) -> int:
    val = await r.get(key)
    return int(val) if val else 0


cache_monitor = CacheMonitor()
