# Image untuk server online (Render, Koyeb, Fly.io, Cloud Run, dll.)
FROM python:3.11-slim
ENV PYTHONUNBUFFERED=1 \
    PORT=8550
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 8550
CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT:-8550}"]
