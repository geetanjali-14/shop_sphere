import os
from celery import Celery
import meilisearch
from app.core.config import settings
from app.db.session import SessionLocal
from app.models.product import Product, Platform, ProductListing

celery_app = Celery("scraper", broker=settings.REDIS_URL)

@celery_app.task
def seed_mock_data():
    db = SessionLocal()
    try:
        meili_client = meilisearch.Client(settings.MEILI_URL, settings.MEILI_MASTER_KEY)
        
        index = meili_client.index('products')
        index.update_filterable_attributes(['lowest_price', 'category', 'brand', 'platforms'])
        
        platforms_data = [
            {"id": 1, "name": "Amazon", "logo_url": "https://upload.wikimedia.org/wikipedia/commons/a/a9/Amazon_logo.svg"},
            {"id": 2, "name": "Flipkart", "logo_url": "https://logos-world.net/wp-content/uploads/2020/11/Flipkart-Logo.png"},
            {"id": 3, "name": "Myntra", "logo_url": "https://upload.wikimedia.org/wikipedia/commons/d/d5/Myntra_logo.png"}
        ]
        
        for p in platforms_data:
            existing = db.query(Platform).filter_by(name=p["name"]).first()
            if not existing:
                platform = Platform(name=p["name"], logo_url=p["logo_url"])
                db.add(platform)
                
        db.commit()
        
        mock_products = [
            {
                "master_title": "MacBook Air M2 2022",
                "description": "Apple M2 chip with 8-core CPU, 8-core GPU",
                "category": "Electronics",
                "brand": "Apple",
                "main_image_url": "https://store.storeimages.cdn-apple.com/4668/as-images.apple.com/is/macbook-air-midnight-select-20220606?wid=904&hei=840&fmt=jpeg&qlt=90&.v=1653084303665",
                "listings": [
                    {"platform_name": "Amazon", "title": "Apple 2022 MacBook Air M2", "price": 999.00, "url": "https://amazon.com"},
                    {"platform_name": "Flipkart", "title": "Apple MacBook Air 2022", "price": 1050.00, "url": "https://flipkart.com"}
                ]
            },
            {
                "master_title": "Nike Air Force 1 '07",
                "description": "The radiance lives on in the Nike Air Force 1.",
                "category": "Clothing",
                "brand": "Nike",
                "main_image_url": "https://static.nike.com/a/images/t_PDP_1280_v1/f_auto,q_auto:eco/b7d9211c-26e7-431a-ac24-b0540fb3c00f/air-force-1-07-mens-shoes-jBrhbr.png",
                "listings": [
                    {"platform_name": "Myntra", "title": "Nike Men White Solid Sneakers", "price": 110.00, "url": "https://myntra.com"},
                    {"platform_name": "Amazon", "title": "Nike Air Force 1", "price": 115.00, "url": "https://amazon.com"}
                ]
            }
        ]
        
        meili_docs = []
        for p_data in mock_products:
            prod = db.query(Product).filter_by(master_title=p_data["master_title"]).first()
            if not prod:
                prod = Product(
                    master_title=p_data["master_title"],
                    description=p_data["description"],
                    category=p_data["category"],
                    brand=p_data["brand"],
                    main_image_url=p_data["main_image_url"]
                )
                db.add(prod)
                db.flush()
                
                platforms_included = []
                prices = []
            
                for l_data in p_data["listings"]:
                    plat = db.query(Platform).filter_by(name=l_data["platform_name"]).first()
                    listing = ProductListing(
                        product_id=prod.id,
                        platform_id=plat.id,
                        title=l_data["title"],
                        current_price=l_data["price"],
                        product_url=l_data["url"],
                        image_url=prod.main_image_url
                    )
                    db.add(listing)
                    platforms_included.append(plat.name)
                    prices.append(l_data["price"])
                
                meili_docs.append({
                    "id": prod.id,
                    "master_title": prod.master_title,
                    "category": prod.category,
                    "brand": prod.brand,
                    "main_image_url": prod.main_image_url,
                    "lowest_price": min(prices) if prices else 0,
                    "platforms": platforms_included
                })
        
        db.commit()
        
        if meili_docs:
            index.add_documents(meili_docs)
            
        print("Mock data seeded successfully!")
    except Exception as e:
        print(f"Error seeding data: {e}")
        db.rollback()
    finally:
        db.close()
