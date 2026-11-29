# python:3.11-slim chosen over alpine: motor/pymongo have C extensions for BSON encoding
# that require glibc. slim keeps the image small (~110MB) while ensuring full compatibility.
FROM python:3.11-slim

WORKDIR /app

COPY billing-service/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY billing-service/ .

EXPOSE 8004

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8004"]
