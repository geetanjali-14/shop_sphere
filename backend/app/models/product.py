from sqlalchemy import Column, Integer, String, Float, ForeignKey, DateTime, Boolean, JSON
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
from app.models.base import Base

class Platform(Base):
    __tablename__ = 'platforms'
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True, nullable=False) # e.g., Amazon, Flipkart, Myntra
    base_url = Column(String, nullable=True)
    logo_url = Column(String, nullable=True)

class Product(Base):
    __tablename__ = 'products'
    id = Column(Integer, primary_key=True, index=True)
    master_title = Column(String, index=True, nullable=False)
    description = Column(String, nullable=True)
    category = Column(String, index=True, nullable=True)
    brand = Column(String, index=True, nullable=True)
    main_image_url = Column(String, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    
    listings = relationship("ProductListing", back_populates="product", cascade="all, delete-orphan")

class ProductListing(Base):
    __tablename__ = 'product_listings'
    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey('products.id'), nullable=False)
    platform_id = Column(Integer, ForeignKey('platforms.id'), nullable=False)
    
    platform_product_id = Column(String, index=True, nullable=True) # ASIN or similar
    title = Column(String, nullable=False)
    current_price = Column(Float, nullable=False)
    original_price = Column(Float, nullable=True)
    product_url = Column(String, nullable=False)
    image_url = Column(String, nullable=True)
    rating = Column(Float, nullable=True)
    reviews_count = Column(Integer, nullable=True)
    is_in_stock = Column(Boolean, default=True)
    last_scraped_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    
    # Store dynamic filters like size, color
    metadata_json = Column(JSON, nullable=True)
    
    product = relationship("Product", back_populates="listings")
    platform = relationship("Platform")
    price_history = relationship("PriceHistory", back_populates="listing", cascade="all, delete-orphan")

class PriceHistory(Base):
    __tablename__ = 'price_histories'
    id = Column(Integer, primary_key=True, index=True)
    listing_id = Column(Integer, ForeignKey('product_listings.id'), nullable=False)
    price = Column(Float, nullable=False)
    recorded_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    
    listing = relationship("ProductListing", back_populates="price_history")
