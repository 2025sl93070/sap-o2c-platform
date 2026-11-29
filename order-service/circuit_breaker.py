import pybreaker
import grpc
import os
import order_pb2, order_pb2_grpc

PRICING_HOST   = os.getenv("PRICING_SERVICE_HOST", "pricing-service")
PRICING_PORT   = os.getenv("PRICING_SERVICE_PORT", "50051")
INVENTORY_HOST = os.getenv("INVENTORY_SERVICE_HOST", "inventory-service")
INVENTORY_PORT = os.getenv("INVENTORY_SERVICE_PORT", "50052")

# Circuit breaker: opens after 3 failures, resets after 60 seconds
pricing_breaker = pybreaker.CircuitBreaker(
    fail_max=3,
    reset_timeout=60,
    name="pricing_breaker"
)

inventory_breaker = pybreaker.CircuitBreaker(
    fail_max=3,
    reset_timeout=60,
    name="inventory_breaker"
)

@pricing_breaker
def fetch_price(material_id: str, customer_id: str, quantity: int):
    channel  = grpc.insecure_channel(f"{PRICING_HOST}:{PRICING_PORT}")
    stub     = order_pb2_grpc.PricingServiceStub(channel)
    request  = order_pb2.PriceRequest(
        material_id=material_id,
        customer_id=customer_id,
        quantity=quantity
    )
    response = stub.GetPrice(request, timeout=5)
    return {
        "unit_price":  response.unit_price,
        "total_price": response.total_price,
        "currency":    response.currency,
        "is_fallback": False
    }

def fetch_price_with_fallback(material_id: str, customer_id: str, quantity: int):
    try:
        return fetch_price(material_id, customer_id, quantity)
    except pybreaker.CircuitBreakerError:
        unit_price = 100.0
        return {
            "unit_price":  unit_price,
            "total_price": unit_price * quantity,
            "currency":    "USD",
            "is_fallback": True
        }
    except Exception:
        unit_price = 100.0
        return {
            "unit_price":  unit_price,
            "total_price": unit_price * quantity,
            "currency":    "USD",
            "is_fallback": True
        }

@inventory_breaker
def check_inventory(material_id: str, quantity: int):
    channel  = grpc.insecure_channel(f"{INVENTORY_HOST}:{INVENTORY_PORT}")
    stub     = order_pb2_grpc.InventoryServiceStub(channel)
    request  = order_pb2.InventoryRequest(material_id=material_id, quantity=quantity)
    response = stub.CheckAvailability(request, timeout=5)
    return {
        "available":    response.available,
        "is_available": response.is_available,
        "warehouse":    response.warehouse
    }

def check_inventory_with_fallback(material_id: str, quantity: int):
    try:
        return check_inventory(material_id, quantity)
    except pybreaker.CircuitBreakerError:
        return {"available": 0, "is_available": False, "warehouse": "UNKNOWN"}
    except Exception:
        return {"available": 0, "is_available": False, "warehouse": "UNKNOWN"}
