FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends gcc libpq-dev && rm -rf /var/lib/apt/lists/*

COPY inventory-service/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy proto file and generate stubs inside the container (avoids version mismatch)
COPY proto/order.proto ./proto/order.proto
RUN python -m grpc_tools.protoc -I./proto --python_out=. --grpc_python_out=. ./proto/order.proto

COPY inventory-service/ .

EXPOSE 8003 50052

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8003"]
