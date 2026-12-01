FROM node:22-bookworm-slim AS frontend

WORKDIR /build
COPY frontend/react-app/package.json frontend/react-app/package-lock.json ./frontend/react-app/
RUN npm ci --prefix frontend/react-app
COPY frontend/react-app/ ./frontend/react-app/
COPY shared/ ./shared/
RUN npm run build --prefix frontend/react-app

FROM python:3.11-slim-bookworm

WORKDIR /app
ENV PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src \
    FRONTEND_DIST_DIR=/app/web
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY src/ ./src/
COPY shared/ ./shared/
COPY --from=frontend /build/frontend/react-app/dist/ /app/web/

EXPOSE 10000
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-10000}"]
