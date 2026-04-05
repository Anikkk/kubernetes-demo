"""
PRODUCT SERVICE - Port 8002

Purpose:
- Manage product catalog
- Provide product search and filtering
- Check product availability (inventory)

What's happening in this file:
1. Define a Product data model
2. Create a product database with sample products
3. Provide endpoints to list, search, and filter products
4. This is a READ-HEAVY service (lots of GET requests, few writes)
"""

from fastapi import FastAPI, HTTPException, status, Query
from pydantic import BaseModel
from typing import List, Optional

# Step 1: Create the FastAPI app instance
app = FastAPI(title="Product Service", version="1.0.0")

# Step 2: Define the Product data model
class Product(BaseModel):
    id: int
    name: str
    category: str  # e.g., "electronics", "clothing", "books"
    price: float
    stock: int  # How many units are available
    description: str

    class Config:
        json_schema_extra = {
            "example": {
                "id": 1,
                "name": "Laptop",
                "category": "electronics",
                "price": 999.99,
                "stock": 10,
                "description": "High-performance laptop"
            }
        }

# Step 3: Create a product database with sample data
# In production, this would be a real database
# For learning, we use a dictionary organized by product ID
products_db = {
    1: Product(id=1, name="Laptop", category="electronics", price=999.99, stock=5, description="High-performance laptop"),
    2: Product(id=2, name="Mouse", category="electronics", price=29.99, stock=50, description="Wireless mouse"),
    3: Product(id=3, name="Keyboard", category="electronics", price=79.99, stock=20, description="Mechanical keyboard"),
    4: Product(id=4, name="Monitor", category="electronics", price=299.99, stock=8, description="4K display monitor"),
    5: Product(id=5, name="T-Shirt", category="clothing", price=19.99, stock=100, description="Cotton t-shirt"),
    6: Product(id=6, name="Jeans", category="clothing", price=49.99, stock=30, description="Blue denim jeans"),
    7: Product(id=7, name="Python Book", category="books", price=34.99, stock=15, description="Learn Python programming"),
    8: Product(id=8, name="FastAPI Guide", category="books", price=44.99, stock=12, description="Complete FastAPI tutorial"),
}

# Step 4: Define API endpoints

# Endpoint 1: Get all products
# This shows how to return a list of items
@app.get("/products", response_model=List[Product])
def list_products():
    """
    Get all products in the catalog.
    
    How it works:
    1. Client sends: GET /products
    2. We return all products from the database as a list
    3. Useful for displaying full product catalog
    """
    return list(products_db.values())

# Endpoint 2: Get a single product by ID
@app.get("/products/{product_id}", response_model=Product)
def get_product(product_id: int):
    """
    Get a specific product by its ID.
    
    How it works:
    1. Client sends: GET /products/1
    2. We look up the product in database
    3. Return the product or 404 if not found
    
    This endpoint will be called by Cart Service to validate products before adding to cart!
    """
    if product_id not in products_db:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product with ID {product_id} not found"
        )
    
    return products_db[product_id]

# Endpoint 3: Search products by category
# This shows how to use QUERY PARAMETERS for filtering
@app.get("/products/search/by-category", response_model=List[Product])
def search_by_category(category: str = Query(..., description="Product category to filter by")):
    """
    Search products by category.
    
    How it works:
    1. Client sends: GET /products/search/by-category?category=electronics
    2. We filter products where category matches the query parameter
    3. Return the filtered list
    
    Query parameters are different from path parameters:
    - Path parameter: /products/{product_id} - required, part of URL structure
    - Query parameter: /products?category=X - optional, comes after ? in URL
    """
    # Filter products by matching category (case-insensitive)
    matching_products = [p for p in products_db.values() if p.category.lower() == category.lower()]
    
    if not matching_products:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No products found in category '{category}'"
        )
    
    return matching_products

# Endpoint 4: Search products by price range
@app.get("/products/search/by-price", response_model=List[Product])
def search_by_price(min_price: float = Query(0, description="Minimum price"), 
                   max_price: float = Query(10000, description="Maximum price")):
    """
    Search products by price range.
    
    How it works:
    1. Client sends: GET /products/search/by-price?min_price=100&max_price=500
    2. We filter products where price is between min and max
    3. Return the filtered list
    
    Notice how Query() lets us set default values and descriptions!
    """
    matching_products = [p for p in products_db.values() if min_price <= p.price <= max_price]
    
    if not matching_products:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No products found between ${min_price} and ${max_price}"
        )
    
    return matching_products

# Endpoint 5: Check product availability
# This will be called by Cart Service to validate before adding to cart
@app.get("/products/{product_id}/availability")
def check_availability(product_id: int):
    """
    Check if a product is in stock.
    
    How it works:
    1. Client sends: GET /products/1/availability
    2. We check if the product exists and has stock > 0
    3. Return availability status
    
    This is a KEY endpoint for inter-service communication:
    When Cart Service wants to add a product to cart, it calls this first!
    """
    if product_id not in products_db:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product with ID {product_id} not found"
        )
    
    product = products_db[product_id]
    return {
        "product_id": product_id,
        "name": product.name,
        "available": product.stock > 0,
        "stock": product.stock
    }

# Endpoint 6: Health check
@app.get("/health")
def health_check():
    """
    Health check endpoint.
    """
    return {"status": "healthy", "service": "Product Service"}

# Helper function: Get product or raise 404
# This helps Cart Service and Order Service call us easily
def get_or_404(product_id: int) -> Product:
    """
    Helper function to get a product or raise 404.
    Used by other services when they call us.
    """
    if product_id not in products_db:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product {product_id} not found"
        )
    return products_db[product_id]

# Example usage:
"""
1. List all products:
   GET http://127.0.0.1:8002/products

2. Get a single product:
   GET http://127.0.0.1:8002/products/1

3. Search by category:
   GET http://127.0.0.1:8002/products/search/by-category?category=electronics

4. Search by price range:
   GET http://127.0.0.1:8002/products/search/by-price?min_price=100&max_price=500

5. Check availability:
   GET http://127.0.0.1:8002/products/1/availability

6. Check health:
   GET http://127.0.0.1:8002/health
"""
