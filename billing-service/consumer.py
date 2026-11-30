import asyncio, json, os
import aio_pika
from motor.motor_asyncio import AsyncIOMotorClient
import datetime

RABBITMQ_URL = os.getenv("RABBITMQ_URL", "amqp://guest:guest@rabbitmq:5672/")
MONGODB_URL  = os.getenv("MONGODB_URL", "mongodb://user:password@mongodb:27017")

async def process_billing(message: aio_pika.IncomingMessage):
    async with message.process():
        data = json.loads(message.body.decode())
        client = AsyncIOMotorClient(MONGODB_URL)
        db     = client["billingdb"]
        bill   = {
            "order_id":    data["order_id"],
            "customer_id": data["customer_id"],
            "material_id": data["material_id"],
            "quantity":    data["quantity"],
            "total_price": data["total_price"],
            "currency":    data["currency"],
            "status":      "BILLED",
            "billed_at":   datetime.datetime.utcnow().isoformat()
        }
        await db.bills.insert_one(bill)
        print(f"[Billing] Bill created for order {data['order_id']} — ${data['total_price']}")

async def start_consumer():
    while True:
        try:
            connection = await aio_pika.connect_robust(RABBITMQ_URL)
            channel    = await connection.channel()
            await channel.set_qos(prefetch_count=1)
            queue      = await channel.declare_queue("billing_queue", durable=True)
            await queue.consume(process_billing)
            print("[Billing Consumer] Listening on billing_queue...")
            # Keep alive until connection drops or task is cancelled
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            print("[Billing Consumer] Shutting down.")
            return
        except Exception as e:
            print(f"[Billing Consumer] Error: {e} — retrying in 5s")
            await asyncio.sleep(5)
