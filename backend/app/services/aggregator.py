import asyncio
import json
import logging
from typing import List
import redis.asyncio as redis
from fuzzywuzzy import fuzz

from app.core.config import settings
from .base import AggregatedProduct
from .amazon import AmazonService
from .flipkart import FlipkartService
from .myntra import MyntraService

logger = logging.getLogger(__name__)

class AggregatorService:
    def __init__(self):
        self.services = [
            AmazonService(),
            FlipkartService(),
            MyntraService()
        ]
        # Use a dummy localhost redis if settings does not define it properly
        redis_url = getattr(settings, "REDIS_URL", "redis://localhost:6379/0")
        try:
            self.redis = redis.from_url(redis_url, decode_responses=True)
        except Exception as e:
            logger.warning(f"Could not connect to Redis: {e}")
            self.redis = None

    async def search(self, query: str) -> List[dict]:
        cache_key = f"search:{query.strip().lower()}"
        
        # 1. Check Cache
        if self.redis:
            try:
                cached_data = await self.redis.get(cache_key)
                if cached_data:
                    logger.info(f"Serving cache hit for {query}")
                    return json.loads(cached_data)
            except Exception as e:
                logger.error(f"Redis get error: {e}")

        # 2. Parallel Requests
        tasks = [service.fetch_products(query) for service in self.services]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        combined_products: List[AggregatedProduct] = []
        for res in results:
            if isinstance(res, Exception):
                logger.error(f"A service failed: {res}")
            elif isinstance(res, list):
                combined_products.extend(res)

        # 3. Deduplication (simulating exact match & fuzzy logic)
        unique_products = []
        seen_names = []

        for product in combined_products:
            is_dup = False
            for seen in seen_names:
                # Basic similarity check
                if fuzz.ratio(product.product_name.lower(), seen) > 85:
                    is_dup = True
                    break
            
            if not is_dup:
                unique_products.append(product)
                seen_names.append(product.product_name.lower())

        # 4. Sorting by price (low to high)
        unique_products.sort(key=lambda x: x.price)

        # Convert to primitive dict structure for cache & response
        output_data = [p.dict() for p in unique_products]

        # 5. Set Cache
        if self.redis:
            try:
                await self.redis.setex(cache_key, 3600, json.dumps(output_data))
            except Exception as e:
                logger.error(f"Redis set error: {e}")

        return output_data
