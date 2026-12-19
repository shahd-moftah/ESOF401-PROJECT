# ---------------------------------------------------------------------------
# Dockerfile - builds the image of the Task API
# ---------------------------------------------------------------------------
# 1. Start from a small official Python image (no OS extras we do not need).
FROM python:3.12-slim

# 2. Do not write .pyc files, and print logs immediately (important for Docker).
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# 3. All following commands run inside /app in the image.
WORKDIR /app

# 4. Install dependencies first. This layer is cached and only rebuilt when
#    requirements.txt changes.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 5. Copy the application code (and the tests, so they can run inside the image).
COPY app.py load_test.py pytest.ini ./
COPY tests ./tests

# 6. The app listens on port 5000.
EXPOSE 5000

# 7. Docker itself can check whether the container is healthy.
HEALTHCHECK --interval=15s --timeout=3s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:5000/health', timeout=2).status == 200 else 1)"

# 8. Start the app with gunicorn (a real WSGI server).
#    One worker on purpose: the metrics live in process memory, so one process
#    keeps the counters consistent. Four threads handle requests concurrently.
CMD ["gunicorn", "--workers", "1", "--threads", "4", "--bind", "0.0.0.0:5000", "app:app"]
