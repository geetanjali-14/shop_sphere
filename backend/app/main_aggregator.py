import asyncio
import re
from typing import List, Optional, Dict
from fastapi import FastAPI, Query, HTTPException
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, HttpUrl
from bs4 import BeautifulSoup
import httpx

app = FastAPI(title="ShopSphere Aggregator Service")

@app.get("/")
def read_root():
    return RedirectResponse(url="http://localhost:3000")

# --- Models ---

class ProductListing(BaseModel):
    title: str
    price: int
    image_url: HttpUrl
    product_link: HttpUrl
    platform_source: str

class MasterProduct(BaseModel):
    master_title: str
    listings: List[ProductListing]
    lowest_price: int

# --- Utilities ---

def normalize_price(price_str: str) -> int:
    """
    Converts various price formats (e.g., '₹499.00', 'Rs. 499') into integer.
    """
    if isinstance(price_str, int):
        return price_str
    # Remove currency symbols, commas, and whitespace
    cleaned = re.sub(r'[^\d.]', '', str(price_str))
    try:
        # Handle cases like "499.00"
        return int(float(cleaned))
    except (ValueError, TypeError):
        return 0

def calculate_similarity(s1: str, s2: str) -> float:
    """
    Simple string similarity for deduplication. 
    In production, use TF-IDF or vector embeddings.
    """
    s1, s2 = s1.lower(), s2.lower()
    matches = sum(1 for word in s1.split() if word in s2)
    return matches / max(len(s1.split()), len(s2.split()), 1)

# --- Scraper Placeholders ---

async def scrape_amazon(query: str) -> List[Dict]:
    """
    Async placeholder for Amazon. 
    In reality, this would use httpx/playwright and BeautifulSoup.
    """
    await asyncio.sleep(1.2) # Simulate network latency
    return [
        {"title": "Blue Cotton Top", "price": "₹899", "image_url": "https://amazon.com/img1.jpg", "product_link": "https://amazon.com/p1", "platform_source": "amazon"},
        {"title": "Summer Floral Dress", "price": "1,200", "image_url": "https://amazon.com/img2.jpg", "product_link": "https://amazon.com/p2", "platform_source": "amazon"},
    ]

async def scrape_flipkart(query: str) -> List[Dict]:
    await asyncio.sleep(0.8)
    return [
        {"title": "Blue Casual Top", "price": "Rs. 850", "image_url": "https://flipkart.com/img1.jpg", "product_link": "https://flipkart.com/p1", "platform_source": "flipkart"},
    ]

async def scrape_myntra(query: str) -> List[Dict]:
    await asyncio.sleep(1.0)
    return [
        {"title": "Floral Printed Top", "price": "999.00", "image_url": "https://myntra.com/img1.jpg", "product_link": "https://myntra.com/p1", "platform_source": "myntra"},
    ]

# --- Core Logic ---

def deduplicate_products(all_listings: List[ProductListing]) -> List[MasterProduct]:
    """
    Groups similar listings into 'Master Product' objects.
    """
    master_products: List[MasterProduct] = []
    
    for listing in all_listings:
        found_match = False
        for master in master_products:
            # Threshold of 0.7 for title similarity
            if calculate_similarity(listing.title, master.master_title) > 0.7:
                master.listings.append(listing)
                master.lowest_price = min(master.lowest_price, listing.price)
                found_match = True
                break
        
        if not found_match:
            master_products.append(MasterProduct(
                master_title=listing.title,
                listings=[listing],
                lowest_price=listing.price
            ))
    
    return master_products

@app.get("/search", response_model=List[MasterProduct])
async def unified_search(
    q: str = Query(..., description="Search query"),
    min_price: Optional[float] = Query(None, alias="min_p"),
    max_price: Optional[float] = Query(None, alias="max_p"),
    platforms: Optional[List[str]] = Query(["amazon", "flipkart", "myntra"])
):
    """
    Main aggregator endpoint.
    """
    # 1. Trigger scrapers concurrently using asyncio.gather
    tasks = []
    if "amazon" in platforms: tasks.append(scrape_amazon(q))
    if "flipkart" in platforms: tasks.append(scrape_flipkart(q))
    if "myntra" in platforms: tasks.append(scrape_myntra(q))
    
    # Execution wait is bounded by the slowest scraper (~1.2s in placeholders)
    results_lists = await asyncio.gather(*tasks)
    
    # 2. Flatten and Normalize results
    flat_results: List[ProductListing] = []
    for results in results_lists:
        for item in results:
            # Normalize price using the cleaner utility
            item["price"] = normalize_price(item["price"])
            
            # Filter by price before validation/deduplication to save compute
            if min_price is not None and item["price"] < min_price:
                continue
            if max_price is not None and item["price"] > max_price:
                continue
                
            try:
                flat_results.append(ProductListing(**item))
            except Exception as e:
                # Log or handle validation errors silently for resilience
                continue

    # 3. Deduplicate into Master Products
    master_products = deduplicate_products(flat_results)
    
    return master_products

if __name__ == "__main__":
    import uvicorn
    # Run the service
    uvicorn.run(app, host="0.0.0.0", port=8000)
