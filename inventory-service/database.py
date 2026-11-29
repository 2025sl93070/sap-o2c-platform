from sqlalchemy import create_engine, Column, String, Integer, DateTime
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import os, datetime

Base = declarative_base()

class InventoryItem(Base):
    __tablename__ = "inventory"
    id          = Column(String, primary_key=True, index=True)
    material_id = Column(String, nullable=False, unique=True, index=True)
    description = Column(String, nullable=True)
    quantity    = Column(Integer, default=0)
    warehouse   = Column(String, default="WH-01")
    updated_at  = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

def get_engine():
    DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://user:password@localhost:5432/inventorydb")
    return create_engine(DATABASE_URL)

def get_session_factory():
    return sessionmaker(autocommit=False, autoflush=False, bind=get_engine())

def SessionLocal():
    factory = get_session_factory()
    return factory()

def get_db():
    factory = get_session_factory()
    db = factory()
    try:
        yield db
    finally:
        db.close()

def init_db():
    Base.metadata.create_all(bind=get_engine())
