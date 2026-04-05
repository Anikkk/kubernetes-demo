from fastapi import FastAPI
app = FastAPI()

item = []

@app.get("/")
def root():
    return {"message": "Hello World"}

@app.post("/items")
def create_item(item: str):
    item.append(item)
    return {"message": "Item created successfully"}
