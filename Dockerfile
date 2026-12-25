# Multi-stage build: Node.js frontend + Python backend
FROM node:22-alpine AS frontend
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --production=false
COPY . .
RUN npm run build

FROM python:3.12-slim AS backend
WORKDIR /app

# System dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr tesseract-ocr-rus tesseract-ocr-eng \
    libgl1-mesa-glx libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy backend code
COPY backend/ ./backend/
COPY db_migrations/ ./db_migrations/
COPY server_wrapper.py .

# Copy frontend build from previous stage
COPY --from=frontend /app/dist ./dist

# Environment
ENV HOST=0.0.0.0
ENV PORT=8000
ENV UVICORN_WORKERS=4

EXPOSE 8000
CMD ["python", "server_wrapper.py"]
