from pydantic import BaseModel
from typing import Optional, List

class AggregatedProduct(BaseModel):
    product_name: str
    price: float
    image_url: str
    product_link: str
    source: str
    rating: Optional[float] = None

class PlatformService:
    async def fetch_products(self, query: str) -> List[AggregatedProduct]:
        """
        Fetch products from the platform. Implementations should handle API logic,
        rate limits, normalization to AggregatedProduct, and fallback mechanisms.
        """
        raise NotImplementedError
