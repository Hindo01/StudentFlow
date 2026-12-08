FROM python:3.11-slim

WORKDIR /app

# Installation des dependances Python
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copie du code backend et frontend
COPY backend/ ./backend/
COPY frontend/ ./frontend/

# Expose le port Flask + WebSocket
EXPOSE 5000

ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1

CMD ["python", "-m", "backend.app"]
