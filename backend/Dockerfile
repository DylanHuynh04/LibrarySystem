FROM python:3.11-slim AS runtime
WORKDIR /app
COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY backend ./backend
ENV PYTHONPATH=/app APP_ENV=production
EXPOSE 8000
CMD ["uvicorn", "backend.src.bootstrap.app:app", "--host", "0.0.0.0", "--port", "8000"]
