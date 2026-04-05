# E-Commerce Microservices Architecture

## Overview
This project demonstrates how to build a scalable e-commerce system using **FastAPI microservices**. Each service is independent, can be deployed separately, and can scale independently—making it perfect for **Kubernetes deployment**.

## Services

### 1. User Service (Port 8001)
**Purpose:** Handle user registration, authentication, and profile management.
- Endpoints: POST /users (create), GET /users/{id} (get user)
- Database: In-memory (user data)
- Responsibility: User authentication and profile data

### 2. Product Service (Port 8002)
**Purpose:** Manage product catalog, inventory, and product information.
- Endpoints: GET /products (list all), GET /products/{id} (get one), GET /products?category=X (filter)
- Database: In-memory (product data)
- Responsibility: Product data, inventory, search/filtering

### 3. Cart Service (Port 8003)
**Purpose:** Handle shopping cart operations.
- Endpoints: POST /cart/add (add item), GET /cart/{user_id} (view cart), DELETE /cart/{user_id}/items/{product_id} (remove)
- Database: In-memory (cart sessions)
- Responsibility: Cart CRUD operations
- **Calls:** Product Service (to validate products before adding)

### 4. Order Service (Port 8004)
**Purpose:** Manage order creation and order history.
- Endpoints: POST /orders (create from cart), GET /orders/{user_id} (order history)
- Database: In-memory (order data)
- Responsibility: Order lifecycle management
- **Calls:** Cart Service (to fetch cart) + Product Service (to validate items)

## Architecture Flow

```
Client Request
    ↓
[User Service] ← → [Product Service]
    ↓                    ↑
[Cart Service] ← → [Product Service]
    ↓                    ↑
[Order Service] ← → [Product Service]
    ↓
Client Response
```

## How Services Communicate

Services communicate via **HTTP REST calls** using the `requests` library:

1. **Cart Service** calls **Product Service** to validate products before adding to cart
2. **Order Service** calls **Cart Service** to fetch cart contents
3. **Order Service** calls **Product Service** to verify product availability

This is a simple synchronous pattern. In production, you might use message queues (RabbitMQ, Kafka) for async communication.

## Setup & Running

1. **Install dependencies:**
   ```bash
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. **Run each service in a separate terminal:**
   ```bash
   # Terminal 1: User Service
   uvicorn user_service.main:app --port 8001 --reload
   
   # Terminal 2: Product Service
   uvicorn product_service.main:app --port 8002 --reload
   
   # Terminal 3: Cart Service
   uvicorn cart_service.main:app --port 8003 --reload
   
   # Terminal 4: Order Service
   uvicorn order_service.main:app --port 8004 --reload
   ```

3. **Test the services:**
   - User Service: `http://127.0.0.1:8001/docs`
   - Product Service: `http://127.0.0.1:8002/docs`
   - Cart Service: `http://127.0.0.1:8003/docs`
   - Order Service: `http://127.0.0.1:8004/docs`

## Key Learning Points

- **Separation of Concerns:** Each service has a single responsibility
- **Independent Scaling:** Scale only the services you need (e.g., if products are accessed more, scale Product Service)
- **Inter-service Communication:** How services talk to each other over HTTP
- **Error Handling:** What happens when one service calls another and it fails
- **Kubernetes-Ready:** Each service can be containerized and deployed independently

## What's Next?

After understanding these services, you'll learn:
1. How to add real databases (PostgreSQL, MongoDB)
2. How to containerize with Docker
3. How to deploy to Kubernetes
4. How to use API gateways like Kong or Nginx
5. How to implement load balancing and service discovery
