# Build the Vite frontend, then run it from the FastAPI service.
FROM node:20-bookworm-slim AS web-build

WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

COPY frontend ./frontend
RUN npm run build

FROM python:3.11-slim AS runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PORT=8000 \
    BILL_MASTER_STORE_FILE=/app/.data/store.json

WORKDIR /app

COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

COPY backend ./backend
COPY --from=web-build /app/frontend/dist ./frontend/dist
COPY .env.example ./

RUN mkdir -p /app/.data

EXPOSE 8000
VOLUME ["/app/.data"]

CMD ["sh", "-c", "exec python -m uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port \"${PORT}\""]
