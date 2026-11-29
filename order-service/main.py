import uuid, json, os
from fastapi import FastAPI, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
import aio_pika
from database import Order, OrderStatus, get_db, init_db
from circuit_breaker import fetch_price_with_fallback, check_inventory_with_fallback

app = FastAPI(title="SAP O2C - Order Service", version="1.0.0")

RABBITMQ_URL = os.getenv("RABBITMQ_URL", "amqp://guest:guest@rabbitmq:5672/")

@app.on_event("startup")
def startup():
    import time
    for i in range(10):
        try:
            init_db()
            break
        except Exception as e:
            print(f"DB not ready, retrying ({i+1}/10)...")
            time.sleep(5)

# --- Schemas ---
class OrderCreate(BaseModel):
    customer_id: str
    material_id: str
    quantity: int

class OrderResponse(BaseModel):
    id: str
    customer_id: str
    material_id: str
    quantity: int
    unit_price: float | None
    total_price: float | None
    currency: str
    status: str
    is_fallback_price: bool = False

# --- Health ---
@app.get("/health")
def health():
    return {"status": "healthy", "service": "order-service"}

# --- Create Order ---
@app.post("/orders", response_model=OrderResponse)
async def create_order(payload: OrderCreate, db: Session = Depends(get_db)):
    # 1. Check inventory via gRPC (Inventory Service)
    inventory = check_inventory_with_fallback(payload.material_id, payload.quantity)
    if not inventory["is_available"]:
        raise HTTPException(
            status_code=400,
            detail=f"Insufficient stock. Available: {inventory['available']}"
        )

    # 2. Fetch price via gRPC (Pricing Service) with circuit breaker
    pricing = fetch_price_with_fallback(payload.material_id, payload.customer_id, payload.quantity)

    # 3. Save order to DB
    order = Order(
        id          = str(uuid.uuid4()),
        customer_id = payload.customer_id,
        material_id = payload.material_id,
        quantity    = payload.quantity,
        unit_price  = pricing["unit_price"],
        total_price = pricing["total_price"],
        currency    = pricing["currency"],
        status      = OrderStatus.CONFIRMED
    )
    db.add(order)
    db.commit()
    db.refresh(order)

    # 4. Publish event to RabbitMQ (Billing Service consumes async)
    try:
        connection = await aio_pika.connect_robust(RABBITMQ_URL)
        async with connection:
            channel = await connection.channel()
            await channel.declare_queue("billing_queue", durable=True)
            message = {
                "order_id":   order.id,
                "customer_id": order.customer_id,
                "material_id": order.material_id,
                "quantity":    order.quantity,
                "total_price": order.total_price,
                "currency":    order.currency
            }
            await channel.default_exchange.publish(
                aio_pika.Message(
                    body=json.dumps(message).encode(),
                    delivery_mode=aio_pika.DeliveryMode.PERSISTENT
                ),
                routing_key="billing_queue"
            )
    except Exception:
        pass  # Billing is async — order is confirmed regardless

    return OrderResponse(
        id               = order.id,
        customer_id      = order.customer_id,
        material_id      = order.material_id,
        quantity         = order.quantity,
        unit_price       = order.unit_price,
        total_price      = order.total_price,
        currency         = order.currency,
        status           = order.status,
        is_fallback_price= pricing.get("is_fallback", False)
    )

# --- Get Order ---
@app.get("/orders/{order_id}", response_model=OrderResponse)
def get_order(order_id: str, db: Session = Depends(get_db)):
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return order

# --- List Orders ---
@app.get("/orders")
def list_orders(db: Session = Depends(get_db)):
    return db.query(Order).all()

# --- Cancel Order ---
@app.patch("/orders/{order_id}/cancel")
def cancel_order(order_id: str, db: Session = Depends(get_db)):
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    order.status = OrderStatus.CANCELLED
    db.commit()
    return {"message": "Order cancelled", "order_id": order_id}

# --- Circuit Breaker Status ---
@app.get("/circuit-breaker/status")
def circuit_breaker_status():
    from circuit_breaker import pricing_breaker, inventory_breaker
    return {
        "pricing_breaker":   {"state": pricing_breaker.current_state,   "fail_count": pricing_breaker.fail_counter},
        "inventory_breaker": {"state": inventory_breaker.current_state, "fail_count": inventory_breaker.fail_counter}
    }
