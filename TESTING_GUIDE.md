# Testing Guide: Running All 4 Microservices

## Quick Start

### 1. Activate Virtual Environment
```bash
source .venv/bin/activate
```

### 2. Install Dependencies (if not done already)
```bash
pip install -r requirements.txt
```

### 3. Run All 4 Services in Separate Terminals

**Terminal 1 - User Service (Port 8001):**
```bash
uvicorn user_service.main:app --port 8001 --reload
```

**Terminal 2 - Product Service (Port 8002):**
```bash
uvicorn product_service.main:app --port 8002 --reload
```

**Terminal 3 - Cart Service (Port 8003):**
```bash
uvicorn cart_service.main:app --port 8003 --reload
```

**Terminal 4 - Order Service (Port 8004):**
```bash
uvicorn order_service.main:app --port 8004 --reload
```

---

## Testing Workflow: Happy Path

Follow these steps in order to test the complete system.

### Step 1: Create a User

**Endpoint:** POST http://127.0.0.1:8001/users

**Body:**
```json
{
  "id": 1,
  "name": "John Doe",
  "email": "john@example.com",
  "age": 30
}
```

**Expected Response:** 201 Created
```json
{
  "id": 1,
  "name": "John Doe",
  "email": "john@example.com",
  "age": 30,
  "created_at": "2024-01-15T10:00:00"
}
```

**What happened:** User Service stored the user in memory.

---

### Step 2: View Available Products

**Endpoint:** GET http://127.0.0.1:8002/products

**Expected Response:** 200 OK
```json
[
  {
    "id": 1,
    "name": "Laptop",
    "category": "electronics",
    "price": 999.99,
    "stock": 5,
    "description": "High-performance laptop"
  },
  {
    "id": 2,
    "name": "Mouse",
    "category": "electronics",
    "price": 29.99,
    "stock": 50,
    "description": "Wireless mouse"
  },
  ...more products...
]
```

**What happened:** Product Service returned all available products.

---

### Step 3: Search Products by Category

**Endpoint:** GET http://127.0.0.1:8002/products/search/by-category?category=electronics

**Expected Response:** 200 OK with only electronics items

**What happened:** Demonstrated query parameter filtering in Product Service.

---

### Step 4: Add Items to Cart (INTER-SERVICE CALL!)

**Endpoint:** POST http://127.0.0.1:8003/cart/1/items

**Body:**
```json
{
  "product_id": 1,
  "quantity": 1,
  "price": 999.99
}
```

**Expected Response:** 200 OK
```json
{
  "message": "Added product 1 to cart",
  "cart": {
    "user_id": 1,
    "items": [
      {
        "product_id": 1,
        "quantity": 1,
        "price": 999.99
      }
    ],
    "total_price": 999.99,
    "created_at": "2024-01-15T10:00:00",
    "updated_at": "2024-01-15T10:00:00"
  }
}
```

**What happened:**
1. Cart Service received the request
2. Cart Service **called Product Service** to validate product 1 exists (HTTP GET to Product Service)
3. Product Service returned the product details
4. Cart Service added item to user's cart
5. Cart Service returned the updated cart

**This is the key moment - inter-service communication!**

---

### Step 5: Add More Items to Cart

**Endpoint:** POST http://127.0.0.1:8003/cart/1/items

**Body:**
```json
{
  "product_id": 2,
  "quantity": 2,
  "price": 29.99
}
```

**Expected Response:** 200 OK with updated cart containing both items

**Total Price Calculate:** Should be 999.99 + (2 × 29.99) = 1,059.97

---

### Step 6: View Cart

**Endpoint:** GET http://127.0.0.1:8003/cart/1

**Expected Response:** 200 OK showing all items in cart

---

### Step 7: Create Order from Cart (COMPLEX ORCHESTRATION!)

**Endpoint:** POST http://127.0.0.1:8004/orders?user_id=1

**Expected Response:** 200 OK
```json
{
  "message": "Order created successfully",
  "order": {
    "id": 1,
    "user_id": 1,
    "items": [
      {"product_id": 1, "quantity": 1, "price": 999.99},
      {"product_id": 2, "quantity": 2, "price": 29.99}
    ],
    "total_price": 1059.97,
    "status": "pending",
    "created_at": "2024-01-15T10:00:00",
    "updated_at": "2024-01-15T10:00:00"
  }
}
```

**What happened (Complex Flow!):**
1. Order Service received the create_order request for user_id=1
2. Order Service **called Cart Service** to get user's cart (HTTP GET)
3. Cart Service returned the cart with 2 items
4. Order Service validated each product:
   - **Called Product Service** for product 1 (HTTP GET)
   - **Called Product Service** for product 2 (HTTP GET)
5. Product Service verified both products exist and are in stock
6. Order Service created an Order object with all items
7. Order Service stored the order in its database
8. Order Service returned the new order

**This shows SERVICE ORCHESTRATION - Order Service coordinates the entire flow!**

---

### Step 8: Get Order Details

**Endpoint:** GET http://127.0.0.1:8004/orders/1

**Expected Response:** 200 OK with the order we just created

---

### Step 9: Check User's Order History

**Endpoint:** GET http://127.0.0.1:8004/orders/user/1

**Expected Response:** 200 OK with all orders for this user

---

### Step 10: Update Order Status

**Endpoint:** PATCH http://127.0.0.1:8004/orders/1/status

**Body:**
```json
{"status": "confirmed"}
```

**Expected Response:** 200 OK with updated status

Try changing status through the lifecycle:
- pending → confirmed → shipped → delivered

---

## Error Scenarios: Testing Failure Handling

### Scenario 1: Add Non-Existent Product to Cart

**Endpoint:** POST http://127.0.0.1:8003/cart/1/items

**Body:**
```json
{
  "product_id": 9999,
  "quantity": 1,
  "price": 100.00
}
```

**Expected Response:** 404 Not Found
```json
{
  "detail": "Product with ID 9999 not found in Product Service"
}
```

**What happened:** Cart Service called Product Service, got 404, and propagated the error.

---

### Scenario 2: Stop Product Service and Try Adding to Cart

1. **Stop Product Service** (Ctrl+C in Terminal 2)
2. Try to add item to cart: POST http://127.0.0.1:8003/cart/1/items

**Expected Response:** 503 Service Unavailable
```json
{
  "detail": "Cannot connect to Product Service. It may be down."
}
```

**What happened:** Cart Service tried to call Product Service, connection failed, returned 503.

**Key Learning:** This shows how microservices are **fragile** - if one goes down, dependent services fail too. We'll learn about circuit breakers and resilience next.

---

### Scenario 3: Create Order with Empty Cart

1. Get a new user ID (create user 2)
2. Try to create order: POST http://127.0.0.1:8004/orders?user_id=2 (user with no items)

**Expected Response:** 400 Bad Request
```json
{
  "detail": "Cannot create order from empty cart"
}
```

---

## Using FastAPI Swagger UI

Each service has built-in API documentation at `/docs`:

- User Service: http://127.0.0.1:8001/docs
- Product Service: http://127.0.0.1:8002/docs
- Cart Service: http://127.0.0.1:8003/docs
- Order Service: http://127.0.0.1:8004/docs

Use the Swagger UI to test endpoints graphically instead of using curl/Postman.

---

## Checking Service Health

All services have a `/health` endpoint for monitoring:

```bash
curl http://127.0.0.1:8001/health
curl http://127.0.0.1:8002/health
curl http://127.0.0.1:8003/health
curl http://127.0.0.1:8004/health
```

Expected response:
```json
{"status": "healthy", "service": "Service Name"}
```

---

## Architecture Visualization: What You Just Built

```
                        CLIENT
                          │
        ┌─────────────────┼─────────────────┐
        │                 │                 │
        ▼                 ▼                 ▼
   [User Service]  [Product Service]  [Cart Service]
   (Port 8001)     (Port 8002)        (Port 8003)
        │                 ▲                 │
        │                 │                 │
        │          ┌──────┴──────┬──────────┘
        │          │             │
        │          │          [Cart Service]
        │          │          Makes HTTP calls to
        │          │          validate products
        │          │
        └──────────┼─────────────┐
                   │             │
                   ▼             ▼
            [Order Service] ←────┘
            (Port 8004)
            
Orchestrates all services:
- Gets cart from Cart Service
- Validates products from Product Service
- Creates and stores orders
```

---

## Key Takeaways

✅ **Separation of Concerns:** Each service has one job (users, products, carts, orders)

✅ **Independent Deployment:** Each service can be deployed separately

✅ **Inter-Service Communication:** Services call each other via HTTP REST

✅ **Error Handling:** Timeouts, 404s, 503s when services fail

✅ **Orchestration:** One service (Order) coordinates multiple services

✅ **Kubernetes Ready:** Each service can be containerized and deployed to K8s

---

## Next Steps

1. **Add Databases:** Replace in-memory storage with PostgreSQL
2. **Add Authentication:** JWT tokens, OAuth
3. **Docker:** Containerize each service
4. **Kubernetes:** Deploy all 4 services to K8s cluster
5. **Service Discovery:** Use Kubernetes DNS for service-to-service calls
6. **Message Queues:** Replace HTTP calls with async messaging (RabbitMQ, Kafka)
7. **Circuit Breakers:** Handle service failures gracefully (resilience patterns)
8. **API Gateway:** Single entry point for all clients
