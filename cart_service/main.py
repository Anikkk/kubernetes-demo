"""
CART SERVICE - Port 8003

Purpose:
- Manage shopping carts
- Add/remove items from cart
- Retrieve cart contents

KEY FEATURE: This service calls Product Service to validate products!
This is the first example of INTER-SERVICE COMMUNICATION.

What's happening:
1. Define Cart and CartItem data models
2. Create in-memory cart storage
3. When adding items, call Product Service to verify product exists
4. Handle errors if Product Service is down
"""

from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel
from typing import List, Dict
import requests
from datetime import datetime
import os

# Step 1: Create the FastAPI app
app = FastAPI(title="Cart Service", version="1.0.0")

# Step 2: Define data models for Cart and CartItem
class CartItem(BaseModel):
    """Represents an item in the cart"""
    product_id: int
    quantity: int
    price: float  # Price at time of adding to cart

class Cart(BaseModel):
    """Represents a shopping cart"""
    user_id: int
    items: List[CartItem]
    total_price: float = 0.0
    created_at: datetime = None
    updated_at: datetime = None

    class Config:
        json_schema_extra = {
            "example": {
                "user_id": 1,
                "items": [
                    {"product_id": 1, "quantity": 1, "price": 999.99}
                ],
                "total_price": 999.99
            }
        }

# Step 3: Create in-memory cart database
# Key: user_id, Value: Cart object
carts_db: Dict[int, Cart] = {}

# Step 4: Configuration for calling other services
# Default works for local dev; override in Docker/Kubernetes via env vars.
PRODUCT_SERVICE_URL = os.getenv("PRODUCT_SERVICE_URL", "http://127.0.0.1:8002")

# Step 5: Helper function to call Product Service
def validate_product(product_id: int) -> dict:
    """
    Call Product Service to validate that a product exists and is in stock.
    
    How it works:
    1. We make an HTTP request to Product Service
    2. We ask for product availability
    3. If Product Service is down or product doesn't exist, we get an error
    4. We handle errors gracefully
    
    This is CRITICAL: It shows how services communicate!
    """
    try:
        # Make a GET request to Product Service
        response = requests.get(
            f"{PRODUCT_SERVICE_URL}/products/{product_id}",
            timeout=5  # Wait max 5 seconds for response
        )
        
        # If product not found (404), raise error
        if response.status_code == 404:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Product with ID {product_id} not found in Product Service"
            )
        
        # If other error, raise error
        if response.status_code != 200:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Product Service returned an error"
            )
        
        # Return the product data
        return response.json()
    
    except requests.exceptions.Timeout:
        # This happens when Product Service is too slow or down
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Product Service is not responding. Please try again later."
        )
    except requests.exceptions.ConnectionError:
        # This happens when Product Service is completely down
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Cannot connect to Product Service. It may be down."
        )
    except Exception as e:
        # Catch any other unexpected errors
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error communicating with Product Service: {str(e)}"
        )

# Step 6: Define endpoints

# Endpoint 1: Create or get a cart for a user
@app.get("/cart/{user_id}", response_model=Cart)
def get_cart(user_id: int):
    """
    Get a user's cart (or empty cart if doesn't exist).
    
    How it works:
    1. Client sends: GET /cart/1
    2. We check if user has a cart
    3. If yes, return it
    4. If no, return an empty cart
    """
    if user_id not in carts_db:
        # Create a new empty cart for this user
        carts_db[user_id] = Cart(
            user_id=user_id,
            items=[],
            total_price=0.0,
            created_at=datetime.now(),
            updated_at=datetime.now()
        )
    
    return carts_db[user_id]

# Endpoint 2: Add item to cart
# THIS CALLS PRODUCT SERVICE!
@app.post("/cart/{user_id}/items")
def add_to_cart(user_id: int, item: CartItem):
    """
    Add an item to user's cart.
    
    How it works:
    1. Client sends: POST /cart/1/items with {"product_id": 1, "quantity": 2, "price": 999.99}
    2. We CALL PRODUCT SERVICE to validate the product exists
    3. If product doesn't exist, Product Service returns 404, we return error
    4. If Product Service is down, we return 503 (Service Unavailable)
    5. If product is valid, we add it to cart
    6. We calculate new total price
    
    This is the KEY EXAMPLE of inter-service communication!
    """
    # Step 1: Validate product by calling Product Service
    product = validate_product(item.product_id)
    
    # Step 2: Get or create cart
    if user_id not in carts_db:
        carts_db[user_id] = Cart(
            user_id=user_id,
            items=[],
            total_price=0.0,
            created_at=datetime.now(),
            updated_at=datetime.now()
        )
    
    cart = carts_db[user_id]
    
    # Step 3: Check if item already in cart
    # If yes, increase quantity; if no, add new item
    existing_item = next((i for i in cart.items if i.product_id == item.product_id), None)
    
    if existing_item:
        # Item already in cart, increase quantity
        existing_item.quantity += item.quantity
    else:
        # New item, add to cart
        cart.items.append(item)
    
    # Step 4: Recalculate total price
    cart.total_price = sum(i.quantity * i.price for i in cart.items)
    
    # Step 5: Update timestamp
    cart.updated_at = datetime.now()
    
    return {
        "message": f"Added product {item.product_id} to cart",
        "cart": cart
    }

# Endpoint 3: Remove item from cart
@app.delete("/cart/{user_id}/items/{product_id}")
def remove_from_cart(user_id: int, product_id: int):
    """
    Remove an item from user's cart.
    """
    if user_id not in carts_db:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Cart for user {user_id} not found"
        )
    
    cart = carts_db[user_id]
    
    # Find and remove the item
    initial_length = len(cart.items)
    cart.items = [i for i in cart.items if i.product_id != product_id]
    
    if len(cart.items) == initial_length:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product {product_id} not found in cart"
        )
    
    # Recalculate total
    cart.total_price = sum(i.quantity * i.price for i in cart.items)
    cart.updated_at = datetime.now()
    
    return {
        "message": f"Removed product {product_id} from cart",
        "cart": cart
    }

# Endpoint 4: Clear entire cart
@app.delete("/cart/{user_id}")
def clear_cart(user_id: int):
    """
    Clear all items from cart.
    """
    if user_id not in carts_db:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Cart for user {user_id} not found"
        )
    
    carts_db[user_id].items = []
    carts_db[user_id].total_price = 0.0
    carts_db[user_id].updated_at = datetime.now()
    
    return {"message": f"Cleared cart for user {user_id}"}

# Endpoint 5: Health check
@app.get("/health")
def health_check():
    """
    Health check endpoint.
    """
    return {"status": "healthy", "service": "Cart Service"}

# Example usage:
"""
1. Get cart (creates empty cart if doesn't exist):
   GET http://127.0.0.1:8003/cart/1

2. Add item to cart (calls Product Service!):
   POST http://127.0.0.1:8003/cart/1/items
   Body: {"product_id": 1, "quantity": 2, "price": 999.99}

3. Remove item from cart:
   DELETE http://127.0.0.1:8003/cart/1/items/1

4. Clear cart:
   DELETE http://127.0.0.1:8003/cart/1

5. Check health:
   GET http://127.0.0.1:8003/health

IMPORTANT: Make sure Product Service is running before testing add_to_cart!
If it's not running, you'll get a "Service Unavailable" error.
"""
