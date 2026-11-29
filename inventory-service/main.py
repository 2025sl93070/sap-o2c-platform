import grpc, uuid, os
from concurrent import futures
from fastapi import FastAPI, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import order_pb2, order_pb2_grpc
from database import InventoryItem, get_db, init_db, Base

app = FastAPI(title="SAP O2C - Inventory Service", version="1.0.0")

# --- gRPC Server ---
class InventoryServicer(order_pb2_grpc.InventoryServiceServicer):
    def CheckAvailability(self, request, context):
        # Create a fresh engine and session for each gRPC call
        DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://user:password@localhost:5432/inventorydb")
        engine = create_engine(DATABASE_URL)
        Session = sessionmaker(bind=engine)
        db = Session()
        try:
            item = db.query(InventoryItem).filter(
                InventoryItem.material_id == request.material_id
            ).first()
            if item:
                return order_pb2.InventoryResponse(
                    material_id  = request.material_id,
                    available    = item.quantity,
                    is_available = item.quantity >= request.quantity,
                    warehouse    = item.warehouse
                )
            return order_pb2.InventoryResponse(
                material_id  = request.material_id,
                available    = 0,
                is_available = False,
                warehouse    = ""
            )
        finally:
            db.close()
            engine.dispose()

def serve_grpc():
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    order_pb2_grpc.add_InventoryServiceServicer_to_server(InventoryServicer(), server)
    server.add_insecure_port("[::]:50052")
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
    return {"status": "healthy", "service": "inventory-service"}

class InventoryCreate(BaseModel):
    material_id: str
    description: str | None = None
    quantity: int
    warehouse: str = "WH-01"

class InventoryUpdate(BaseModel):
    quantity: int

@app.post("/inventory")
def create_inventory(payload: InventoryCreate, db: Session = Depends(get_db)):
    item = InventoryItem(
        id          = str(uuid.uuid4()),
        material_id = payload.material_id,
        description = payload.description,
        quantity    = payload.quantity,
        warehouse   = payload.warehouse
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item

@app.get("/inventory")
def list_inventory(db: Session = Depends(get_db)):
    return db.query(InventoryItem).all()

@app.get("/inventory/{material_id}")
def get_inventory(material_id: str, db: Session = Depends(get_db)):
    item = db.query(InventoryItem).filter(
        InventoryItem.material_id == material_id
    ).first()
    if not item:
        raise HTTPException(status_code=404, detail="Material not found")
    return item

@app.patch("/inventory/{material_id}")
def update_inventory(material_id: str, payload: InventoryUpdate, db: Session = Depends(get_db)):
    item = db.query(InventoryItem).filter(
        InventoryItem.material_id == material_id
    ).first()
    if not item:
        raise HTTPException(status_code=404, detail="Material not found")
    item.quantity = payload.quantity
    db.commit()
    return item
