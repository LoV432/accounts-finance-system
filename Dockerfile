# Image for the Flask app. Used by docker-compose.yml (service "app").
FROM python:3.12-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Install packages first, so this layer is cached when only code changes.
# gunicorn is a production web server (Flask's built-in one is for development).
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt gunicorn

COPY . .

# Don't run as root inside the container.
RUN useradd --create-home appuser
USER appuser

EXPOSE 5000
# 1 worker so db.create_all() at startup never runs twice at the same time;
# 4 threads are plenty for a small office.
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "1", "--threads", "4", "app:app"]
