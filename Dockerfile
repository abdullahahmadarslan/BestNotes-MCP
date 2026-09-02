FROM python:3.12-slim

WORKDIR /app

# Install deps first — separate layer so rebuilds are fast when only code changes
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Non-root user
RUN adduser --disabled-password --no-create-home appuser
USER appuser

EXPOSE 8000

# 2 workers — the server is I/O-bound (waiting on BestNotes API), not CPU-bound
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
