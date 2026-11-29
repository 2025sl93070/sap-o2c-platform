import grpc, uuid, os
from concurrent import futures
from fastapi import FastAPI, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import order_pb2, order_pb2_grpc
from database import PricingCondition, get_db, init_db

app = FastAPI(title="SAP O2C - Pricing Service", version="1.0.0")

# --- gRPC Server ---
class PricingServicer(order_pb2_grpc.PricingServiceServicer):
    def GetPrice(self, request, context):
        # Create a fresh engine and session for each gRPC call
        DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://user:password@localhost:5432/pricingdb")
        engine = create_engine(DATABASE_URL)
        SessionFactory = sessionmaker(bind=engine)
        db = SessionFactory()
        try:
            condition = db.query(PricingCondition).filter(
                PricingCondition.material_id == request.material_id
            ).first()
            if condition:
                total = condition.unit_price * request.quantity
                return order_pb2.PriceResponse(
                    material_id = request.material_id,
                    unit_price  = condition.unit_price,
                    total_price = total,
                    currency    = condition.currency,
                    is_fallback = False
                )
            return order_pb2.PriceResponse(
                material_id = request.material_id,
                unit_price  = 50.0,
                total_price = 50.0 * request.quantity,
                currency    = "USD",
                is_fallback = False
            )
        finally:
            db.close()
            engine.dispose()

def serve_grpc():
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    order_pb2_grpc.add_PricingServiceServicer_to_server(PricingServicer(), server)
    server.add_insecure_port("[::]:50051")
    server.start()
    server.wait_for_termination()

# --- REST Endpoints ---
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
    import threading
    t = threading.Thread(target=serve_grpc, daemon=True)
    t.start()

@app.get("/health")
def health():
    return {"status": "healthy", "service": "pricing-service"}

class PricingCreate(BaseModel):
    material_id: str
    customer_id: str | None = None
    unit_price: float
    currency: str = "USD"

@app.post("/pricing")
def create_pricing(payload: PricingCreate, db: Session = Depends(get_db)):
    condition = PricingCondition(
        id          = str(uuid.uuid4()),
        material_id = payload.material_id,
        customer_id = payload.customer_id,
        unit_price  = payload.unit_price,
        currency    = payload.currency
    )
    db.add(condition)
    db.commit()
    db.refresh(condition)
    return condition

@app.get("/pricing")
def list_pricing(db: Session = Depends(get_db)):
    return db.query(PricingCondition).all()

@app.get("/pricing/{material_id}")
def get_pricing(material_id: str, db: Session = Depends(get_db)):
    return db.query(PricingCondition).filter(
        PricingCondition.material_id == material_id
    ).first()
