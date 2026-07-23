FROM python:3.11-slim

# El contexto de build es la raíz del proyecto (docker-compose usa context: .)
# Así el Dockerfile accede a requirements.txt, src/ y config.py
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

WORKDIR /app/ms-metadatos

EXPOSE 8003

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8003"]
