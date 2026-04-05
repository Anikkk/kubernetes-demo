"""
ORDER SERVICE - Port 8004

Purpose:
- Convert shopping carts into orders
- Track order status and history
- Orchestrate calls to multiple services

KEY FEATURE: This service calls BOTH Cart Service and Product Service!
This shows complex inter-service orchestration.

Why this matters:
- Shows how to coordinate multiple services
- Demonstrates distributed transactions (creating an order involves multiple services)
- Shows error handling when coordinating multiple calls
"""

from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel
from typing import List, Dict
from datetime import datetime
from enum import Enum
import requests
import os

# Step 1: Create FastAPI app
app = FastAPI(title="Order Service", version="1.0.0")

# Step 2: Define data models

class OrderStatus(str, Enum):
    """Possible states of an order"""
    PENDING = "pending"       # Order created, waiting for confirmation
    CONFIRMED = "confirmed"   # Order confirmed
    SHIPPED = "shipped"       # Order shipped
    DELIVERED = "delivered"   # Order delivered

class OrderItem(BaseModel):
    """Item in an order (similar to CartItem)"""
    product_id: int
    quantity: int
    price: float

class Order(BaseModel):
    """Represents a customer order"""
    id: int
    user_id: int
    items: List[OrderItem]
    total_price: float
    status: OrderStatus = OrderStatus.PENDING
    created_at: datetime = None
    updated_at: datetime = None

    class Config:
        json_schema_extra = {
            "example": {
                "id": 1,
                "user_id": 1,
                "items": [{"product_id": 1, "quantity": 1, "price": 999.99}],
                "total_price": 999.99,
                "status": "pending"
            }
        }

# Step 3: Create in-memory order database
# Key: order_id, Value: Order object
orders_db: Dict[int, Order] = {}
# Track next order ID
next_order_id = 1

# Step 4: Configuration for calling other services
# Defaults work for local dev; override in Docker/Kubernetes via env vars.
CART_SERVICE_URL = os.getenv("CART_SERVICE_URL", "http://127.0.0.1:8003")
PRODUCT_SERVICE_URL = os.getenv("PRODUCT_SERVICE_URL", "http://127.0.0.1:8002")

# Step 5: Helper functions for calling other services

def get_user_cart(user_id: int) -> dict:
    """
    Call Cart Service to get user's cart.
    
    How it works:
    1. We make HTTP GET to Cart Service
    2. We get back the cart with all items
    3. We handle errors if Cart Service is down
    """
    try:
        response = requests.get(
            f"{CART_SERVICE_URL}/cart/{user_id}",
            timeout=5
        )
        
        if response.status_code != 200:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to fetch cart from Cart Service"
            )
        
        return response.json()
    
    except requests.exceptions.Timeout:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Cart Service is not responding"
        )
    except requests.exceptions.ConnectionError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Cannot connect to Cart Service"
        )

def validate_product(product_id: int) -> dict:
    """
    Call Product Service to validate product.
    """
    try:
        response = requests.get(
            f"{PRODUCT_SERVICE_URL}/products/{product_id}",
            timeout=5
        )
        
        if response.status_code == 404:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Product {product_id} not found"
            )
        
        if response.status_code != 200:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Product Service error"
            )
        
        return response.json()
    
    except requests.exceptions.Timeout:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Product Service is not responding"
        )
    except requests.exceptions.ConnectionError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Cannot connect to Product Service"
        )

# Step 6: Define endpoints

# Endpoint 1: Create an order from cart
# THIS IS THE COMPLEX ONE - calls multiple services!
@app.post("/orders")
def create_order(user_id: int):
    """
    Create an order from user's shopping cart.
    
    How it works (ORCHESTRATION):
    1. Client sends: POST /orders?user_id=1
    2. We call Cart Service to get the user's cart
    3. We verify cart is not empty
    4. We call Product Service to validate each product
    5. We create an Order object with cart items
    6. We store the order in our database
    7. We return the created order
    
    Notice how we coordinate multiple service calls!
    This is called ORCHESTRATION - one service coordinates others.
    """
    global next_order_id
    
    # Step 1: Get user's cart from Cart Service
    cart = get_user_cart(user_id)
    
    # Step 2: Check if cart is empty
    if not cart.get("items") or len(cart["items"]) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot create order from empty cart"
        )
    
    # Step 3: Validate all products in the cart
    # We do this to make sure all products are still available
    validated_items = []
    total_price = 0.0
    
    for item in cart["items"]:
        # Call Product Service to validate each product
        product = validate_product(item["product_id"])
        
        # Verify it's in stock (optional - depends on business logic)
        if product.get("stock", 0) <= 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Product {item['product_id']} is out of stock"
            )
        
        # Add to validated items
        validated_items.append(OrderItem(
            product_id=item["product_id"],
            quantity=item["quantity"],
            price=item["price"]
        ))
        
        total_price += item["quantity"] * item["price"]
    
    # Step 4: Create the order
    order = Order(
        id=next_order_id,
        user_id=user_id,
        items=validated_items,
        total_price=total_price,
        status=OrderStatus.PENDING,
        created_at=datetime.now(),
        updated_at=datetime.now()
    )
    
    # Step 5: Store in database
    orders_db[next_order_id] = order
    next_order_id += 1
    
    return {
        "message": "Order created successfully",
        "order": order
    }

# Endpoint 2: Get order by ID
@app.get("/orders/{order_id}", response_model=Order)
def get_order(order_id: int):
    """
    Get a specific order by ID.
    """
    if order_id not in orders_db:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order {order_id} not found"
        )
    
    return orders_db[order_id]

# Endpoint 3: Get order history for a user
@app.get("/orders/user/{user_id}", response_model=List[Order])
def get_user_orders(user_id: int):
    """
    Get all orders for a specific user.
    
    How it works:
    1. Client sends: GET /orders/user/1
    2. We filter orders where user_id matches
    3. Return list of user's orders
    """
    user_orders = [o for o in orders_db.values() if o.user_id == user_id]
    
    if not user_orders:
        # Return empty list instead of error (better UX)
        return []
    
    return user_orders

# Endpoint 4: Update order status
# In real world: this might be triggered by payment system or shipping
@app.patch("/orders/{order_id}/status")
def update_order_status(order_id: int, status: OrderStatus):
    """
    Update order status (pending -> confirmed -> shipped -> delivered).
    
    How it works:
    1. Client sends: PATCH /orders/1/status with {"status": "confirmed"}
    2. We find the order
    3. We update its status
    4. Return the updated order
    """
    if order_id not in orders_db:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order {order_id} not found"
        )
    
    order = orders_db[order_id]
    order.status = status
    order.updated_at = datetime.now()
    
    return {
        "message": f"Order status updated to {status}",
        "order": order
    }

# Endpoint 5: Get order summary (useful for dashboards)
@app.get("/orders/summary/all")
def get_orders_summary():
    """
    Get summary of all orders (count, total revenue, etc).
    
    Useful for:
    - Admin dashboards
    - Analytics
    - Business intelligence
    """
    if not orders_db:
        return {
            "total_orders": 0,
            "total_revenue": 0.0,
            "orders_by_status": {}
        }
    
    all_orders = list(orders_db.values())
    total_revenue = sum(o.total_price for o in all_orders)
    
    # Count orders by status
    status_counts = {}
    for order in all_orders:
        status_counts[order.status] = status_counts.get(order.status, 0) + 1
    
    return {
        "total_orders": len(orders_db),
        "total_revenue": total_revenue,
        "orders_by_status": status_counts
    }

# Endpoint 6: Health check
@app.get("/health")
def health_check():
    """
    Health check endpoint.
    """
    return {"status": "healthy", "service": "Order Service"}

# Example usage:
"""
1. Create an order (calls both Cart Service and Product Service!):
   POST http://127.0.0.1:8004/orders?user_id=1

2. Get an order:
   GET http://127.0.0.1:8004/orders/1

3. Get all orders for a user:
   GET http://127.0.0.1:8004/orders/user/1

4. Update order status:
   PATCH http://127.0.0.1:8004/orders/1/status
   Body: {"status": "confirmed"}

5. Get summary of all orders:
   GET http://127.0.0.1:8004/orders/summary/all

6. Check health:
   GET http://127.0.0.1:8004/health

REQUIREMENTS: All services (User, Product, Cart) must be running!
If any service is down, creating an order will fail.
"""
