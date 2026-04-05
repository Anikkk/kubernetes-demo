"""
USER SERVICE - Port 8001

Purpose:
- Handle user registration and profile management
- Store and retrieve user data
- Simple in-memory database for learning

What's happening in this file:
1. We import FastAPI and Pydantic
2. We define a User data model (what a user looks like)
3. We create an in-memory database (a dict that stores users)
4. We define API endpoints (the URLs clients can call)
"""

import os
from datetime import datetime
from typing import Generator

from fastapi import FastAPI, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, EmailStr
from sqlalchemy import create_engine, Integer, String, DateTime
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, Session, sessionmaker

# Step 1: Create the FastAPI app instance
# This creates a web application that can handle HTTP requests
app = FastAPI(title="User Service", version="1.0.0")

# Step 2: Configure the database connection
# When DATABASE_URL is not provided, we fall back to SQLite for local development.
database_url = os.getenv("DATABASE_URL", "sqlite:///./users.db")
connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}

engine = create_engine(database_url, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    pass


class UserRecord(Base):
    """SQLAlchemy model for the users table."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    age: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)


# Step 3: Define the Pydantic schemas used by the API
# These are the shapes of data FastAPI accepts and returns.
class UserCreate(BaseModel):
    id: int
    name: str
    email: EmailStr
    age: int

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "id": 1,
                "name": "John Doe",
                "email": "john@example.com",
                "age": 30,
            }
        }
    )


class UserRead(BaseModel):
    id: int
    name: str
    email: EmailStr
    age: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# Step 4: Create database tables on startup
Base.metadata.create_all(bind=engine)


def get_db() -> Generator[Session, None, None]:
    """Yield a database session for each request and close it afterwards."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# Step 5: Define API endpoints
# An endpoint is a URL that clients can make HTTP requests to

# Endpoint 1: CREATE a new user
# HTTP Method: POST (used to create/submit data)
# Route: /users
# What it does: Accept user data, validate it, store it, return the created user
@app.post("/users", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_user(user: UserCreate, db: Session = Depends(get_db)):
    """
    Create a new user.
    
    How it works:
    1. Client sends: POST /users with JSON body like {"id": 1, "name": "John", "email": "john@example.com", "age": 30}
    2. Pydantic automatically validates the data (checks types, required fields)
    3. We set the created_at timestamp
    4. We store the user in our dictionary
    5. We return the created user with status code 201 (Created)
    """
    existing_user = db.get(UserRecord, user.id)
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"User with ID {user.id} already exists"
        )

    existing_email = db.query(UserRecord).filter(UserRecord.email == user.email).first()
    if existing_email:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"User with email {user.email} already exists"
        )
    
    # Create a new database row from the request body
    user_record = UserRecord(
        id=user.id,
        name=user.name,
        email=user.email,
        age=user.age,
        created_at=datetime.utcnow(),
    )
    
    db.add(user_record)
    db.commit()
    db.refresh(user_record)
    
    return user_record

# Endpoint 2: GET (retrieve) a user by ID
# HTTP Method: GET (used to fetch/retrieve data)
# Route: /users/{user_id}
# What it does: Look up a user by ID, return their data
@app.get("/users/{user_id}", response_model=UserRead)
def get_user(user_id: int, db: Session = Depends(get_db)):
    """
    Get a user by their ID.
    
    How it works:
    1. Client sends: GET /users/1
    2. FastAPI extracts user_id from the URL (the underscores convert it to int)
    3. We check if user exists in our database
    4. If found: return the user data
    5. If not found: return 404 Not Found error
    """
    user_record = db.get(UserRecord, user_id)
    if not user_record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User with ID {user_id} not found"
        )
    
    return user_record

# Endpoint 3: GET all users (for viewing all registered users)
@app.get("/users", response_model=list[UserRead])
def list_users(db: Session = Depends(get_db)):
    """
    Get all registered users.
    
    How it works:
    1. Client sends: GET /users
    2. We return all users from the database as a list
    """
    return db.query(UserRecord).order_by(UserRecord.id).all()


# Endpoint 4: Delete a user
@app.delete("/users/{user_id}")
def delete_user(user_id: int, db: Session = Depends(get_db)):
    """
    Delete a user by ID.

    This is useful for learning the full CRUD flow:
    - Create
    - Read one
    - Read all
    - Delete
    """
    user_record = db.get(UserRecord, user_id)
    if not user_record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User with ID {user_id} not found"
        )

    db.delete(user_record)
    db.commit()
    return {"message": f"User {user_id} deleted successfully"}

# Endpoint 5: Health check
# This is a simple endpoint to check if the service is running
@app.get("/health")
def health_check():
    """
    Health check endpoint - used by Kubernetes and load balancers
    to verify the service is alive and responding.
    """
    return {"status": "healthy", "service": "User Service", "database": database_url.split("://")[0]}

# Example usage (for testing):
"""
1. Create a user:
   POST http://127.0.0.1:8001/users
   Body: {"id": 1, "name": "John Doe", "email": "john@example.com", "age": 30}

2. Get the user:
   GET http://127.0.0.1:8001/users/1

3. Get all users:
   GET http://127.0.0.1:8001/users

4. Delete a user:
    DELETE http://127.0.0.1:8001/users/1

5. Check health:
   GET http://127.0.0.1:8001/health
"""
