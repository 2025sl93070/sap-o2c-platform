from sqlalchemy import create_engine, Column, String, Float, DateTime
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import os, datetime

Base = declarative_base()

class PricingCondition(Base):
    __tablename__ = "pricing_conditions"
    id          = Column(String, primary_key=True, index=True)
    material_id = Column(String, nullable=False, index=True)
    customer_id = Column(String, nullable=True)
    unit_price  = Column(Float, nullable=False)
    currency    = Column(String, default="USD")
    valid_from  = Column(DateTime, default=datetime.datetime.utcnow)
    valid_to    = Column(DateTime, nullable=True)

def get_engine():
    DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://user:password@localhost:5432/pricingdb")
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
