import asyncio, os
from fastapi import FastAPI
from motor.motor_asyncio import AsyncIOMotorClient
from consumer import start_consumer
import datetime

MONGODB_URL = os.getenv("MONGODB_URL", "mongodb://user:password@mongodb:27017")

app = FastAPI(title="SAP O2C - Billing Service", version="1.0.0")

@app.on_event("startup")
async def startup():
    asyncio.create_task(start_consumer())

@app.get("/health")
def health():
    return {"status": "healthy", "service": "billing-service"}

@app.get("/bills")
async def list_bills():
    client = AsyncIOMotorClient(MONGODB_URL)
    db     = client["billingdb"]
    bills  = await db.bills.find({}, {"_id": 0}).to_list(100)
    return bills

@app.get("/bills/{order_id}")
async def get_bill(order_id: str):
    client = AsyncIOMotorClient(MONGODB_URL)
    db     = client["billingdb"]
    bill   = await db.bills.find_one({"order_id": order_id}, {"_id": 0})
    if not bill:
        return {"message": "Bill not yet generated (async processing)"}
    return bill
