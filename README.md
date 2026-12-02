# SAP Order-to-Cash (O2C) Platform
**Team TriByte** — Anushka Saini (2025sl93070) · Anshu Kushwaha (2025sl93057) · Ayushi Setiya (2025sl93103)

---

## Architecture

```
Client (Postman / curl)
        │
        ▼ REST
  NGINX API Gateway (:80)
        │
        ▼ REST
  Order Service (:8001)
        ├── gRPC ──► Pricing Service (:8002 / :50051)
        ├── gRPC ──► Inventory Service (:8003 / :50052)
        └── RabbitMQ ──► Billing Service (:8004)
```

| Service | Port | Data Store |
|---------|------|-----------|
| Order Service | 8001 | PostgreSQL (orderdb) |
| Pricing Service | 8002 / gRPC 50051 | PostgreSQL (pricingdb) |
| Inventory Service | 8003 / gRPC 50052 | PostgreSQL (inventorydb) |
| Billing Service | 8004 | MongoDB (billingdb) |

---

## Prerequisites

- Docker Desktop
- Minikube (`brew install minikube`)
- kubectl (`brew install kubectl`)
- Docker Hub account (`2025sl93070`)

---

## Part 1 — Run with Docker Compose (Local)

```bash
# 1. Clone the repo
git clone https://github.com/2025sl93070/sap-o2c-platform.git
cd sap-o2c-platform

# 2. Create .env file
cp .env.example .env

# 3. Start everything (one command)
docker compose up --build

# All services, databases, RabbitMQ and NGINX start automatically
# with health-based ordering — no manual steps needed
```

### Verify all services are healthy
```bash
curl http://localhost/health                        # NGINX Gateway
curl http://localhost:8001/health                   # Order Service
curl http://localhost:8002/health                   # Pricing Service
curl http://localhost:8003/health                   # Inventory Service
curl http://localhost:8004/health                   # Billing Service
```

### Seed test data
```bash
# Add a pricing condition
curl -X POST http://localhost/api/pricing \
  -H "Content-Type: application/json" \
  -d '{"material_id": "MAT-001", "unit_price": 250.0, "currency": "USD"}'

# Add inventory stock
curl -X POST http://localhost/api/inventory \
  -H "Content-Type: application/json" \
  -d '{"material_id": "MAT-001", "description": "Laptop", "quantity": 100, "warehouse": "WH-01"}'
```

### Create an order
```bash
curl -X POST http://localhost/api/orders \
  -H "Content-Type: application/json" \
  -d '{"customer_id": "CUST-001", "material_id": "MAT-001", "quantity": 2}'
```

### Check the bill (async — wait 2-3 seconds)
```bash
curl http://localhost/api/bills
```

---

## Part 2 — Push Images to Docker Hub

```bash
# Login
docker login

# Build and push all images
docker compose build
docker push 2025sl93070/order-service:1.0.0
docker push 2025sl93070/pricing-service:1.0.0
docker push 2025sl93070/inventory-service:1.0.0
docker push 2025sl93070/billing-service:1.0.0
```

---

## Part 3 — Deploy on Kubernetes (Minikube)

```bash
# 1. Start Minikube
minikube start

# 2. Create secret from .env file (never commit real credentials)
kubectl create secret generic o2c-secrets \
  --from-env-file=.env \
  --dry-run=client -o yaml | kubectl apply -f -

# 3. Apply all manifests
kubectl apply -f k8s/configmap.yaml
kubectl apply -f k8s/postgres-order.yaml
kubectl apply -f k8s/postgres-pricing.yaml
kubectl apply -f k8s/postgres-inventory.yaml
kubectl apply -f k8s/mongodb.yaml
kubectl apply -f k8s/rabbitmq.yaml
kubectl apply -f k8s/pricing-service.yaml
kubectl apply -f k8s/inventory-service.yaml
kubectl apply -f k8s/order-service.yaml
kubectl apply -f k8s/billing-service.yaml
kubectl apply -f k8s/nginx-ingress.yaml

# 4. Wait for all pods to be running (takes 2-3 minutes)
kubectl get pods -w

# 5. Get the service URL (macOS with Docker driver)
minikube service nginx-gateway
# Keep this terminal open — use the printed URL for all curl commands below

# 6. Seed test data (replace URL with output from step 5)
curl -X POST <URL>/api/pricing \
  -H "Content-Type: application/json" \
  -d '{"material_id":"MAT-001","material_name":"Laptop","unit_price":500.0,"currency":"USD"}'

curl -X POST <URL>/api/inventory \
  -H "Content-Type: application/json" \
  -d '{"material_id":"MAT-001","material_name":"Laptop","quantity":100,"warehouse":"WH-01"}'

# 7. Create an order
curl -X POST <URL>/api/orders \
  -H "Content-Type: application/json" \
  -d '{"customer_id":"CUST-999","material_id":"MAT-001","quantity":2}'

# 8. Check bill (wait 3-5 seconds)
sleep 5 && curl <URL>/api/bills
```

---

## Circuit Breaker Demo

```bash
# Step 1: Show system healthy
curl http://localhost/api/circuit-breaker/status

# Step 2: Stop Pricing Service
docker compose stop pricing-service

# Step 3: Send 4 requests — watch breaker open after 3 failures
for i in 1 2 3 4; do
  curl -X POST http://localhost/api/orders \
    -H "Content-Type: application/json" \
    -d '{"customer_id":"CUST-001","material_id":"MAT-001","quantity":1}'
  echo ""
done
# Requests 1-3: fail_count increases
# Request 4: circuit OPEN — fallback price $100 returned, order still confirmed

# Step 4: Check breaker state
curl http://localhost/api/circuit-breaker/status

# Step 5: Restart and wait 60s for reset
docker compose start pricing-service
sleep 60
curl -X POST http://localhost/api/orders \
  -H "Content-Type: application/json" \
  -d '{"customer_id":"CUST-001","material_id":"MAT-001","quantity":1}'
# Circuit CLOSED — real price returned again
```

**Circuit Breaker Config:** fail_max=3 · reset_timeout=60s

---

## Kubernetes Self-Healing Demo

```bash
# Terminal 1 — watch pods live
kubectl get pods -w

# Terminal 2 — delete a pod
kubectl delete pod $(kubectl get pods -l app=order-service -o jsonpath='{.items[0].metadata.name}')

# Terminal 1 shows: old pod Terminating → new pod Pending → Running
# Requests still succeed because 2nd replica handles traffic

# Verify
kubectl get pods
# Shows 2 order-service pods running (ReplicaSet restored desired count)
```

---

## API Reference

### Order Service (port 8001)
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/orders` | Create a new order |
| GET | `/orders` | List all orders |
| GET | `/orders/{id}` | Get order by ID |
| PATCH | `/orders/{id}/cancel` | Cancel an order |
| GET | `/circuit-breaker/status` | Check circuit breaker state |
| GET | `/health` | Health check |

### Pricing Service (port 8002)
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/pricing` | Add pricing condition |
| GET | `/pricing` | List all pricing |
| GET | `/pricing/{material_id}` | Get price for material |
| GET | `/health` | Health check |

### Inventory Service (port 8003)
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/inventory` | Add inventory item |
| GET | `/inventory` | List all inventory |
| GET | `/inventory/{material_id}` | Get stock for material |
| PATCH | `/inventory/{material_id}` | Update stock quantity |
| GET | `/health` | Health check |

### Billing Service (port 8004)
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/bills` | List all bills |
| GET | `/bills/{order_id}` | Get bill for order |
| GET | `/health` | Health check |

---

## Swagger Docs
Each service exposes auto-generated API docs:
- Order: http://localhost:8001/docs
- Pricing: http://localhost:8002/docs
- Inventory: http://localhost:8003/docs
- Billing: http://localhost:8004/docs
