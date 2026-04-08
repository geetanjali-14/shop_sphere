from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
import meilisearch
from app.db.session import SessionLocal
from app.models.product import Product, ProductListing
from app.core.config import settings

router = APIRouter()
meili_client = meilisearch.Client(settings.MEILI_URL, settings.MEILI_MASTER_KEY)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

from app.services.aggregator import AggregatorService

aggregator_service = AggregatorService()

@router.get("/search")
async def search_products(
    query: str = Query(..., alias="q", description="The search query"),
    min_price: Optional[float] = None, 
    max_price: Optional[float] = None,
    platforms: Optional[str] = None
):
    try:
        # Standard live aggregation search fetching from all sources
        results = await aggregator_service.search(query=query)
        
        # Optional: post-filter if min_price/max_price applied
        if min_price is not None:
             results = [r for r in results if r['price'] >= min_price]
        if max_price is not None:
             results = [r for r in results if r['price'] <= max_price]
             
        # Frontend backward compatibility mapping & new frontend unified support
        mapped_results = []
        for r in results:
            mapped_results.append({
                # NextJS backward compatibility keys
                "id": abs(hash(r['product_name'] + r['source'])) % (10 ** 8),
                "master_title": r['product_name'],
                "category": r.get('category', 'General'),
                "brand": r.get('brand', r['source']),
                "main_image_url": r['image_url'],
                "lowest_price": r['price'],
                "platforms": [r['source']],
                
                # New standard API requested keys included inline
                "product_name": r['product_name'],
                "price": r['price'],
                "image_url": r['image_url'],
                "product_link": r['product_link'],
                "source": r['source'],
                "rating": r.get('rating')
            })
            
        return mapped_results
    except Exception as e:
        print(f"Aggregation search error: {e}")
        return []

@router.get("/product/{product_id}")
def get_product(product_id: int, db: Session = Depends(get_db)):
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    
    return {
        "id": product.id,
        "master_title": product.master_title,
        "description": product.description,
        "category": product.category,
        "brand": product.brand,
        "main_image_url": product.main_image_url,
        "listings": [
            {
                "id": l.id,
                "platform": l.platform.name,
                "title": l.title,
                "current_price": l.current_price,
                "product_url": l.product_url,
                "logo_url": l.platform.logo_url
            } for l in product.listings
        ]
    }

@router.post("/trigger-mock-scrape")
def trigger_scrape():
    from app.workers.scraper import seed_mock_data
    seed_mock_data.delay()
    return {"message": "Mock data generation triggered in background."}
