from sqlalchemy import create_engine, Column, String, Integer, Float, DateTime, Enum
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import os, enum, datetime

Base = declarative_base()

class OrderStatus(str, enum.Enum):
    PENDING   = "PENDING"
    CONFIRMED = "CONFIRMED"
    CANCELLED = "CANCELLED"

class Order(Base):
    __tablename__ = "orders"
    id          = Column(String, primary_key=True, index=True)
    customer_id = Column(String, nullable=False)
    material_id = Column(String, nullable=False)
    quantity    = Column(Integer, nullable=False)
    unit_price  = Column(Float, nullable=True)
    total_price = Column(Float, nullable=True)
    currency    = Column(String, default="USD")
    status      = Column(String, default=OrderStatus.PENDING)
    created_at  = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at  = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

def get_engine():
    DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://user:password@localhost:5432/orderdb")
    return create_engine(DATABASE_URL)

def get_session_factory():
    return sessionmaker(autocommit=False, autoflush=False, bind=get_engine())

def get_db():
    factory = get_session_factory()
    db = factory()
    try:
        yield db
    finally:
        db.close()

def init_db():
    Base.metadata.create_all(bind=get_engine())
